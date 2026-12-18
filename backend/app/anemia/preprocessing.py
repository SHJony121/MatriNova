from collections.abc import Callable
from dataclasses import dataclass

import cv2
import numpy as np

from .feature_extraction import extract, light_features
from .image_quality import ScreeningError, check_quality
from .roi_extraction import segment


@dataclass
class Prepared:
    image: np.ndarray
    sclera: np.ndarray
    lid: np.ndarray
    corrected: np.ndarray
    features: dict[str, float]
    quality: dict
    method: str

    def crop(self) -> np.ndarray:
        x, y, w, h = cv2.boundingRect(self.lid.astype(np.uint8))
        roi = self.corrected[y : y + h, x : x + w].copy()
        roi[~self.lid[y : y + h, x : x + w]] = 0
        return roi


def prepare(
    rgb: np.ndarray, finder: Callable[[np.ndarray], np.ndarray]
) -> Prepared:
    quality = check_quality(rgb)
    sclera, lid, method = segment(rgb, finder)
    corrected, features = light_features(rgb, sclera, lid)
    return Prepared(rgb, sclera, lid, corrected, features, quality, method)


def pediatric_roi(rgba: np.ndarray) -> Prepared:
    """Presegmented CP-AnemiC benchmark only. No sclera or maternal inference."""
    if rgba is None or rgba.ndim != 3 or rgba.shape[2] != 4:
        raise ScreeningError("alpha_missing", "Expected an RGBA conjunctiva crop")
    rgb, lid = rgba[:, :, :3], rgba[:, :, 3] > 127
    if lid.sum() < 100 or lid.all():
        raise ScreeningError("alpha_invalid", "Expected a nonempty alpha mask")
    return Prepared(
        rgb, np.zeros_like(lid), lid, rgb, extract(rgb, lid, {}), {}, "alpha"
    )
