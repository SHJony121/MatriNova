"""Conservative eye geometry and color checks for upright photos."""

from collections.abc import Callable
from functools import lru_cache
from threading import Lock

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

from ..config import QUALITY, Quality
from .image_quality import ScreeningError, validate_masks

_lock = Lock()


@lru_cache(maxsize=1)
def _mesh():
    import mediapipe as mp

    return mp.solutions.face_mesh.FaceMesh(
        static_image_mode=True,
        max_num_faces=2,
        refine_landmarks=True,
        min_detection_confidence=0.65,
    )


def close_mesh() -> None:
    with _lock:
        if _mesh.cache_info().currsize:
            _mesh().close()
            _mesh.cache_clear()


def eye_boxes(rgb: np.ndarray) -> list[tuple[int, int, int, int]]:
    h, w = rgb.shape[:2]
    try:
        with _lock:
            faces = _mesh().process(rgb).multi_face_landmarks
    except ImportError:
        return []
    if not faces:
        return []
    if len(faces) != 1:
        raise ScreeningError("multiple_faces", "একবারে একটি চোখের ছবি দিন।")
    points = faces[0].landmark
    boxes = []
    for left, right, top, bottom in [(33, 133, 159, 145), (362, 263, 386, 374)]:
        x1, x2 = sorted([points[i].x * w for i in (left, right)])
        width = x2 - x1
        y1, y2 = points[top].y * h, points[bottom].y * h
        if (
            width >= 100
            and y2 > y1
            and abs(points[left].y - points[right].y) * h < 0.4 * width
        ):
            boxes.append(
                (
                    max(0, int(x1)),
                    max(0, int(y1 - 0.05 * width)),
                    min(w, int(x2)),
                    min(h, int(y2 + 0.36 * width)),
                )
            )
    if not boxes:
        raise ScreeningError("roi_small", "নিচের পাতাসহ একটি চোখের কাছ থেকে ছবি তুলুন।")
    return boxes


def _component(mask: np.ndarray, scale: int) -> np.ndarray:
    """Remove thin bridges and fill small interruptions, without restoring glare."""
    small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (scale, scale))
    cleaned = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, small)
    joined = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, small, iterations=3)
    contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    region = np.zeros_like(joined)
    if contours:
        cv2.drawContours(region, [max(contours, key=cv2.contourArea)], -1, 1, -1)
    return (region > 0) & mask


def _segment(eye: np.ndarray, q: Quality) -> tuple[np.ndarray, np.ndarray]:
    h, w = eye.shape[:2]
    invalid = ScreeningError(
        "roi_missing", "একটি চোখ সোজা রেখে মণি, সাদা অংশ ও নিচের পাতার ভেতরটা স্পষ্ট করে তুলুন।"
    )
    if h < 100 or not 0.5 <= w / h <= 2.3:
        raise invalid
    y, x = np.ogrid[:h, :w]
    center = (x > 0.07 * w) & (x < 0.93 * w)
    upper = center & (y > 0.05 * h) & (y < 0.64 * h)
    raw = eye.astype(np.float32)
    peak, low = raw.max(2), raw.min(2)
    glare = (peak > 0.95 * 255) & (peak - low < 0.08 * peak)
    clean = (
        (peak < 251)
        & (low > 32)
        & ~cv2.dilate(glare.astype("uint8"), np.ones((5, 5), np.uint8)).astype(bool)
    )
    smooth = cv2.GaussianBlur(raw, (0, 0), max(1, w / 250))
    r, g, b = cv2.split(smooth)
    gray = cv2.cvtColor(smooth, cv2.COLOR_RGB2GRAY)
    # Sclera is a contiguous, relatively bright, low-chroma surface.
    bright = max(112, np.percentile(gray[upper], 85) - 23)
    candidates = (
        upper & clean & (gray > bright) & (peak - low < 0.35 * peak) & (r - g < 34)
    )
    size = max(3, (w // 110) | 1)
    sclera = _component(candidates, size)
    if sclera.sum() < q.min_sclera:
        raise invalid
    sx, sy, sw, sh = cv2.boundingRect(sclera.astype("uint8"))
    if sw < 0.22 * w or sh < 0.07 * h or sy + sh < 0.30 * h:
        raise invalid
    # Require a darker iris/pupil adjacent to the sclera, above its lower edge.
    end = np.max(sclera * y, axis=0)
    iris = (
        (gray < min(115, bright * 0.67))
        & (x > 0.16 * w)
        & (x < 0.84 * w)
        & (y < sy + sh * 0.84)
    )
    radius = max(4, int(0.035 * w))
    cores = cv2.distanceTransform(iris.astype(np.uint8), cv2.DIST_L2, 5) >= radius
    near = cv2.distanceTransform((~sclera).astype(np.uint8), cv2.DIST_L2, 5) < w * 0.19
    if not (cores & near).any():
        raise invalid

    # Follow the lower scleral arc, interpolating over vessels and reflections.
    valid = np.flatnonzero(end)
    arc = np.interp(np.arange(w), valid, end[valid])
    arc = gaussian_filter1d(median_filter(arc, size=size * 3), max(1, w * 0.025))
    depth = (y - arc) / w
    zone = (
        center
        & (x >= sx)
        & (x < sx + sw)
        & (depth > 0.015)
        & (depth < 0.39)
        & (y < h * 0.91)
    )
    rs, gs, bs = np.median(raw[sclera], axis=0)
    red = r - g * (rs / gs)
    # Exposed mucosa is pinker than sclera. Reject the yellow/orange cast of skin.
    pink = (red > 14) & (b - g * (bs / gs) + 0.32 * red > -10) & (gray > 62)
    band = _component(pink & zone & clean & ~sclera, size)
    if band.sum() < q.min_lid:
        raise invalid
    # Locate the drop in redness at the mucosa/skin boundary. A static band
    # under the sclera often includes skin, particularly with shallow eversion.
    signal = cv2.GaussianBlur(red, (0, 0), max(1.0, w * 0.014))
    step = max(3, int(w * 0.035))
    drop = np.roll(signal, step, axis=0) - np.roll(signal, -step, axis=0)
    edge = np.where(band & (depth > 0.07) & (depth < 0.37), drop + 0.35 * signal, 0.0)
    bottom = edge.argmax(0)
    cols = np.flatnonzero((edge.max(0) > 23) & (drop[bottom, np.arange(w)] > 8))
    if len(cols) < 0.20 * w or np.median(bottom[cols] - arc[cols]) > 0.355 * w:
        raise invalid
    curve = np.interp(np.arange(w), cols, bottom[cols])
    base = gaussian_filter1d(median_filter(curve, size=size * 4 + 1), max(1, w * 0.018))
    interior = (y > np.maximum(arc + 0.04 * w, base - 0.067 * w)) & (
        y < base - 0.012 * w
    )
    supported = (x >= cols.min()) & (x <= cols.max()) & (abs(base - bottom) < 0.045 * w)
    supported &= (drop[bottom, np.arange(w)] > 8) & (abs(np.gradient(base)) < 1.5)
    lid = _component(band & interior & supported, max(3, size // 2 | 1))
    if np.count_nonzero(lid.any(0)) < 0.27 * w:
        raise invalid
    # A second, similarly red band below the chosen edge suggests we selected
    # the fornix. Reject ambiguous boundaries, as well as spill onto skin.
    below = (y > base + 0.04 * w) & (y < base + 0.11 * w) & lid.any(0)
    if not below.any() or np.median(red[lid]) - np.median(red[below]) < 16:
        raise invalid
    validate_masks(sclera, lid, q)
    return sclera, lid


def _outline(
    eye: np.ndarray, finder: Callable[[np.ndarray], np.ndarray], q: Quality
) -> tuple[np.ndarray, np.ndarray]:
    """The rules decide whether the photo is usable. The network outlines the lid."""
    sclera, _ = _segment(eye, q)
    lid = finder(eye)
    # The inner lower lid of an upright eye lies below the sclera.
    if lid.any() and np.nonzero(lid)[0].mean() <= np.nonzero(sclera)[0].mean():
        raise ScreeningError(
            "roi_unclear", "নিচের পাতার ভেতরটা স্পষ্ট নয়। পাতাটি আরও টেনে আবার ছবি তুলুন।"
        )
    sclera = sclera & ~lid
    validate_masks(sclera, lid, q)
    return sclera, lid


def segment(
    rgb: np.ndarray,
    finder: Callable[[np.ndarray], np.ndarray],
    q: Quality = QUALITY,
) -> tuple[np.ndarray, np.ndarray, str]:
    boxes = eye_boxes(rgb)
    if not boxes:  # Single-eye macro photographs have no complete face to landmark.
        return *_outline(rgb, finder, q), "closeup"
    choices = []
    for x1, y1, x2, y2 in boxes:
        try:
            a, b = _outline(rgb[y1:y2, x1:x2], finder, q)
        except ScreeningError:
            continue
        masks = np.zeros((2, *rgb.shape[:2]), dtype=bool)
        masks[:, y1:y2, x1:x2] = a, b
        choices.append(masks)
    if not choices:
        raise ScreeningError("roi_missing", "নিচের পাতা ও চোখের সাদা অংশ আরও কাছে থেকে তুলুন।")
    return *max(choices, key=lambda m: m[1].sum()), "face_mesh"
