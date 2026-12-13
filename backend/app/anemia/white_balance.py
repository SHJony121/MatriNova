import cv2
import numpy as np

from ..config import QUALITY, Quality
from .image_quality import ScreeningError


def lab(pixels: np.ndarray) -> np.ndarray:
    # OpenCV's float RGB2Lab applies the sRGB inverse transfer function internally.
    return cv2.cvtColor(
        pixels.reshape(-1, 1, 3).astype(np.float32) / 255, cv2.COLOR_RGB2Lab
    ).reshape(-1, 3)


def balance(
    rgb: np.ndarray, sclera: np.ndarray, q: Quality = QUALITY
) -> tuple[np.ndarray, dict]:
    ref = rgb[sclera]
    if not len(ref):
        raise ScreeningError("sclera", "চোখের সাদা অংশ স্পষ্ট করে ছবি তুলুন।")
    med = np.median(ref, axis=0)
    if med.min() <= 1:
        raise ScreeningError("sclera", "চোখের সাদা অংশে আলো ঠিক নেই। আবার তুলুন।")
    yellow = float(np.median(lab(ref)[:, 2]))
    gains = np.clip((med @ [0.2126, 0.7152, 0.0722]) / med, 1 / q.max_gain, q.max_gain)
    flagged = yellow > q.yellow_b
    corrected = (
        rgb.copy()
        if flagged
        else np.clip(np.rint(rgb * gains.astype(np.float32)), 0, 255).astype(np.uint8)
    )
    return corrected, {
        "sclera_r": float(med[0]),
        "sclera_g": float(med[1]),
        "sclera_b": float(med[2]),
        "sclera_lab_b": yellow,
        "possible_icterus": flagged,
    }
