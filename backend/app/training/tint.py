"""Simulated changes of light for training and validation. Never used on live photos.

EYES-DEFY was photographed under one fixed LED. Phone photos are not, and a model
fitted only to that LED shifts by more than 2 g/dL under warm or cool light.
"""

import numpy as np

from ..anemia.feature_extraction import light_features

COPIES = 8
SEED = 42
MAX_PIXELS = 20_000  # per region, enough for stable percentiles


def gains(rng: np.random.Generator) -> np.ndarray:
    """Per-channel gains: warm/cool and green casts of about 10%, plus exposure."""
    cast = rng.normal(0, [0.08, 0.03, 0.10], (COPIES, 3))
    return np.exp(cast + rng.normal(0, 0.10, (COPIES, 1)))


def tinted_features(
    rgb: np.ndarray, sclera: np.ndarray, lid: np.ndarray, row: int
) -> list[dict[str, float]]:
    rng = np.random.default_rng([SEED, row])

    def sample(mask):
        pixels = rgb[mask]
        if len(pixels) > MAX_PIXELS:
            pixels = pixels[rng.choice(len(pixels), MAX_PIXELS, replace=False)]
        return pixels

    white, red = sample(sclera), sample(lid)
    strip = np.vstack([white, red]).astype(np.float64)
    is_white = (np.arange(len(strip)) < len(white))[None]
    copies = []
    for gain in gains(rng):
        tinted = np.clip(np.rint(strip * gain), 0, 255).astype(np.uint8)[None]
        copies.append(light_features(tinted, is_white, ~is_white)[1])
    return copies
