from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
    _HEIF_ENABLED = True
except ImportError:
    _HEIF_ENABLED = False

from ..config import MAX_BYTES, MAX_PIXELS, QUALITY, Quality

ALLOWED_FORMATS = ["JPEG", "PNG", "WEBP", "HEIF"] if _HEIF_ENABLED else ["JPEG", "PNG", "WEBP"]
ALLOWED_MIME_MAP = {
    "JPEG": {"image/jpeg"},
    "PNG": {"image/png"},
    "WEBP": {"image/webp"},
    "HEIF": {"image/heic", "image/heif", "image/heic-sequence", "image/heif-sequence"},
}


class ScreeningError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.status = code, status


def read_image(
    source: Path | str | bytes, mime: str | None = None, quality: Quality = QUALITY
) -> np.ndarray:
    """Bound decoded dimensions before loading. Apply EXIF exactly once."""
    try:
        if isinstance(source, bytes):
            data = source
        else:
            with Path(source).open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ScreeningError("too_large", "১৫ MB-এর মধ্যে ছবি দিন।", 413)
        with Image.open(BytesIO(data), formats=ALLOWED_FORMATS) as im:
            if im.width * im.height > MAX_PIXELS:
                raise ScreeningError("too_large", "২৪ মেগাপিক্সেলের মধ্যে ছবি দিন।", 413)
            normalized_mime = (mime or "").lower()
            if normalized_mime and normalized_mime != "application/octet-stream":
                if normalized_mime not in ALLOWED_MIME_MAP.get(im.format or "", set()):
                    raise ScreeningError(
                        "format", "ছবির ফরম্যাট মিলছে না। JPEG, PNG, WebP বা HEIC দিন।", 415
                    )
            if min(im.size) < quality.min_side:
                raise ScreeningError("resolution", "আরও বেশি রেজোলিউশনে চোখের ছবি তুলুন।")
            if getattr(im, "is_animated", False) or im.mode not in ("RGB", "RGBA", "P"):
                raise ValueError
            if (im.mode == "RGBA" or "transparency" in im.info) and im.convert(
                "RGBA"
            ).getchannel("A").getextrema()[0] != 255:
                raise ScreeningError(
                    "transparent", "স্বচ্ছ অংশ ছাড়া সম্পূর্ণ চোখের ছবি দিন।", 400
                )
            if im.format == "JPEG":
                im.draft("RGB", (quality.max_side, quality.max_side))
            rgb = ImageOps.exif_transpose(im).convert("RGB")
            rgb.thumbnail((quality.max_side,) * 2, Image.Resampling.LANCZOS)
            return np.array(rgb)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ScreeningError(
            "invalid_image", "সঠিক রঙিন JPEG, PNG, WebP বা HEIC ছবি দিন।", 400
        ) from exc


def check_quality(rgb: np.ndarray, q: Quality = QUALITY) -> dict:
    if min(rgb.shape[:2]) < q.min_side:
        raise ScreeningError("resolution", "কাছ থেকে বেশি রেজোলিউশনে ছবি তুলুন।")
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    light = float(gray.mean())
    if light < q.dark or np.mean(gray < 10) > 0.5:
        raise ScreeningError("dark", "আলো কম। জানালার পাশে প্রাকৃতিক আলোতে ছবি তুলুন।")
    if light > q.bright or np.mean(gray > 246) > 0.45:
        raise ScreeningError("bright", "আলো বেশি। সরাসরি সূর্যের আলো এড়িয়ে ছবি তুলুন।")
    focus = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    if focus < q.min_focus:
        raise ScreeningError("blur", "ছবি ঝাপসা। ফোন স্থির রেখে ফোকাস করে আবার তুলুন।")
    return {"focus": focus, "brightness": light}


def validate_masks(sclera: np.ndarray, lid: np.ndarray, q: Quality = QUALITY) -> None:
    area = lid.size * q.min_area_fraction
    if sclera.sum() < max(q.min_sclera, area) or lid.sum() < max(q.min_lid, area):
        raise ScreeningError(
            "roi_small", "চোখের সাদা অংশ ও নিচের পাতার ভেতরটা আরও কাছ থেকে দেখান।"
        )
    if np.any(sclera & lid) or lid.mean() > 0.32 or sclera.mean() > 0.48:
        raise ScreeningError(
            "roi_invalid", "একটি চোখ ও নিচের পাতার ভেতরটা স্পষ্ট করে আবার তুলুন।"
        )
