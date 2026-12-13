import os
from dataclasses import dataclass
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.getenv("ANEMIA_MODELS", BASE / "models"))
PRIVATE_DIR = Path(os.getenv("ANEMIA_PRIVATE", BASE / "private"))
MAX_BYTES = 15 * 1024**2
MAX_PIXELS = 24_000_000
PIPELINE = "eye-v1"
HUE_CUTOFF = 0.95  # Dimauro et al., eq. 2, normalized HSI hue


@dataclass(frozen=True)
class Quality:
    min_side: int = 240
    max_side: int = 960
    dark: float = 40
    bright: float = 229
    min_focus: float = 12
    min_sclera: int = 350
    min_lid: int = 400
    min_area_fraction: float = 0.004
    max_gain: float = 1.45
    yellow_b: float = 18


QUALITY = Quality(
    **{
        key: type(default)(os.environ["ANEMIA_" + key.upper()])
        for key, default in vars(Quality()).items()
        if "ANEMIA_" + key.upper() in os.environ
    }
)
