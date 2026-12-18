import base64
import json
import os
from pathlib import Path
from uuid import uuid4

from ..config import PRIVATE_DIR
from ..schemas import Answers, Patient
from .clinical_rules import screening
from .image_quality import read_image
from .inference import estimate, load_finder
from .preprocessing import prepare
from .visualization import render


def analyze_anemia(
    image_path: str | Path | bytes,
    regular_iron: bool,
    long_term_paleness: bool,
    family_transfusion: bool,
    pregnancy_weeks: int | None = None,
    *,
    mime: str | None = None,
    debug_overlay: bool = False,
) -> dict:
    answers = Answers(
        iron=regular_iron, pallor=long_term_paleness, family=family_transfusion
    )
    weeks = (
        Patient(weeks=pregnancy_weeks).weeks if pregnancy_weeks is not None else None
    )
    p = prepare(read_image(image_path, mime), load_finder())
    folder = PRIVATE_DIR / uuid4().hex
    folder.mkdir(mode=0o700, parents=True)
    (folder / "features.json").write_text(json.dumps(p.features, allow_nan=False))
    keep = os.environ.get("ANEMIA_SAVE_DEBUG") == "1"
    overlay = None
    if keep or debug_overlay:
        jpeg = render(p, folder if keep else None)
        if debug_overlay:
            overlay = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
    raw, meta = estimate(p)
    # One display precision for both the rule and the number seen by the worker.
    hb = round(raw, 1)
    mae = meta["mae"]
    result = screening(
        hb,
        answers,
        weeks,
        bool(p.features["possible_icterus"]),
        meta["screening"]["cutoff"],
    )
    result.update(value=f"{hb:.1f} g/dL", debug_overlay=overlay)
    result["metrics"].update(
        hb=hb,
        hb_mae=round(mae, 2),
        hb_lower=round(max(0, hb - mae), 1),
        hb_upper=round(hb + mae, 1),
        erythema_index=p.features["ei_mean"],
        hhr=p.features["hhr"],
        focus=p.quality["focus"],
        brightness=p.quality["brightness"],
        roi_method=p.method,
        model_version=meta["version"],
        research_only=True,
    )
    return result
