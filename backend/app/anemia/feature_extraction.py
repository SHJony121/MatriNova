import numpy as np

from ..config import HUE_CUTOFF
from .white_balance import balance, lab

RAW = "raw_"  # colors before white balance


def high_hue_ratio(pixels: np.ndarray, threshold: float = HUE_CUTOFF) -> float:
    """Suner ratio with the EYES-DEFY HSI cutoff. Achromatic pixels count only in N."""
    if not pixels.size or not 0 <= threshold <= 1:
        raise ValueError("Expected ROI pixels and a normalized hue threshold")
    r, g, b = pixels.reshape(-1, 3).astype(np.float64).T
    # HSI polar hue in [0,1). atan2(0,0) is zero for gray.
    hue = (np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b) / (2 * np.pi)) % 1
    return float(np.mean(hue > threshold))


def erythema_index(pixels: np.ndarray) -> np.ndarray:
    r, g = pixels.astype(np.float64).T[:2]
    return np.log(np.maximum(r, 1)) - np.log(np.maximum(g, 1))


def extract(rgb: np.ndarray, lid: np.ndarray, reference: dict) -> dict[str, float]:
    pixels = rgb[lid]
    if not len(pixels):
        raise ValueError("Empty conjunctiva")
    light, a, b = lab(pixels).T
    values = {
        "ei": erythema_index(pixels),
        "lab_l": light,
        "lab_a": a,
        "lab_b": b,
        "lab_ratio": np.divide(a, b, where=np.abs(b) >= 1, out=np.zeros_like(a)),
        "red_chroma": pixels[:, 0] / np.maximum(pixels.sum(axis=1), 1),
    }
    features = {}
    for name, data in values.items():
        stats = [data.mean(), data.std(), *np.percentile(data, [25, 50, 75])]
        for stat, value in zip(("mean", "std", "p25", "median", "p75"), stats):
            features[f"{name}_{stat}"] = float(value)
    features["hhr"] = high_hue_ratio(pixels)
    features.update({k: float(v) for k, v in reference.items()})
    if not np.isfinite(list(features.values())).all():
        raise ValueError("Nonfinite features")
    return features


def light_features(
    rgb: np.ndarray, sclera: np.ndarray, lid: np.ndarray
) -> tuple[np.ndarray, dict[str, float]]:
    """Balanced image, and colors both after and before white balance."""
    corrected, reference = balance(rgb, sclera)
    features = extract(corrected, lid, reference)
    raw = extract(rgb, lid, {})
    return corrected, features | {RAW + k: v for k, v in raw.items()}
