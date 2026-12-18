"""Only use locally trained, trusted joblib artifacts. Never download during a request."""

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from sklearn.utils.validation import check_is_fitted

from ..config import HUE_CUTOFF, MODEL_DIR, PIPELINE, QUALITY
from ..training.models import CANDIDATES, columns, predict
from .embeddings import Encoder
from .image_quality import ScreeningError
from .lid_finder import FILE, LidFinder, live_finder
from .preprocessing import Prepared


def unavailable() -> ScreeningError:
    return ScreeningError(
        "model_unavailable",
        "প্রশিক্ষিত মডেলটি নেই বা ব্যবহার করা যাচ্ছে না। কোনো Hb নির্ণয় হয়নি।",
        503,
    )


@lru_cache(maxsize=1)
def _load(directory: Path, metadata_bytes: bytes, artifact_times: tuple):
    meta = json.loads(metadata_bytes)
    config = meta["preprocessing"]
    name = meta["model_type"]
    neural = name in ("cnn", "hybrid")
    if (
        name not in CANDIDATES
        or config["pipeline"] != PIPELINE
        or config["dataset"] != "EYES-DEFY-ANEMIA"
        or config["quality"] != vars(QUALITY)
        or config["hue_cutoff"] != HUE_CUTOFF
        or not 0 <= meta["mae"] < math.inf
        or not 0 < meta["screening"]["cutoff"] < math.inf
    ):
        raise unavailable()
    for file in ["anemia_model.joblib", FILE] + (["encoder.pt"] if neural else []):
        if (
            hashlib.sha256((directory / file).read_bytes()).hexdigest()
            != meta["sha256"][file]
        ):
            raise unavailable()
    model = joblib.load(directory / "anemia_model.joblib")
    check_is_fitted(model)
    encoder = Encoder(directory / "encoder.pt") if neural else None
    return model, meta, encoder


def load_finder(directory: Path = MODEL_DIR) -> LidFinder:
    try:
        return live_finder(directory)
    except Exception as exc:
        raise unavailable() from exc


def estimate(p: Prepared, directory: Path = MODEL_DIR) -> tuple[float, dict]:
    try:
        # Invalidate the cache if an operator removes or replaces a checkpoint.
        model_path, encoder_path = (
            directory / "anemia_model.joblib",
            directory / "encoder.pt",
        )
        times = (
            (directory / FILE).stat().st_mtime_ns,
            model_path.stat().st_mtime_ns,
            encoder_path.stat().st_mtime_ns if encoder_path.exists() else None,
        )
        model, meta, encoder = _load(
            directory, (directory / "model_metadata.json").read_bytes(), times
        )
        name = meta["model_type"]
        names = columns(name, list(p.features), 576 if encoder else 0)
        if names != meta["features"]:
            raise unavailable()
        data = [p.features[k] for k in names if k in p.features]
        if encoder:
            data.extend(encoder.embed([p.crop()])[0])
        hb = float(predict(model, np.array([data], dtype=float), name)[0])
        if not math.isfinite(hb) or hb <= 0:
            raise unavailable()
        return hb, meta
    except ScreeningError:
        raise
    except Exception as exc:
        raise unavailable() from exc
