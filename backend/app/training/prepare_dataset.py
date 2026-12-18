"""Prepare one feature row per accepted sample and report every exclusion."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from ..anemia.embeddings import Encoder
from ..anemia.image_quality import ScreeningError, read_image
from ..anemia.lid_finder import LidFinder
from ..anemia.preprocessing import pediatric_roi, prepare
from ..anemia.roi_extraction import close_mesh
from ..config import BASE, HUE_CUTOFF, PIPELINE, QUALITY
from .dataset_loader import CP, EYES, write_rows
from .tint import tinted_features


def read_mask(path: str) -> np.ndarray | None:
    """Some release PNGs have broken iCCP CRCs. Decode unmodified pixel chunks only.

    Avoids a libpng warning that corrupts the Windows stderr handle after FaceMesh.
    Never rewrite the source, or use this routine for uploaded images.
    """
    data = Path(path).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    chunks = bytearray(data[:8])
    pos = 8
    while pos + 12 <= len(data):
        end = pos + 12 + int.from_bytes(data[pos : pos + 4], "big")
        if end > len(data):
            return None
        if data[pos + 4 : pos + 8] in {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}:
            chunks.extend(data[pos:end])
        pos = end
    return cv2.imdecode(np.frombuffer(chunks, np.uint8), cv2.IMREAD_UNCHANGED)


def overlap(path: str, predicted: np.ndarray) -> dict:
    """Only used after segmentation for an audit. Handle 8/16-bit and white/alpha backgrounds."""
    if not path:
        return {}
    mask = read_mask(path)
    if mask is None or mask.ndim != 3:
        return {}
    if mask.dtype == np.uint16:
        mask = mask // 257
    truth = mask[:, :, :3].min(2) < 245
    if mask.shape[2] == 4:
        truth &= mask[:, :, 3] > 127
    truth = (
        cv2.resize(
            truth.astype(np.uint8),
            predicted.shape[::-1],
            interpolation=cv2.INTER_NEAREST,
        )
        > 0
    )
    if not 0 < truth.mean() < 0.5:
        return {}
    match = (predicted & truth).sum()
    return {
        "precision": float(match / predicted.sum()),
        "iou": float(match / (predicted | truth).sum()),
    }


def load_rgba(path: Path | str) -> np.ndarray:
    # Some CP files are readable by Pillow but not the EYES mask decoder.
    with Image.open(path, formats=["PNG"]) as image:
        if image.mode != "RGBA":
            raise ScreeningError("alpha_missing", "Presegmented RGBA required")
        return np.array(image)


def build(
    manifest: Path,
    dataset: str,
    out: Path,
    cnn: bool = True,
    *,
    group_unit: str = "patient",
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with manifest.open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["dataset_name"] == dataset]
    if not rows:
        raise ValueError(f"No {dataset} rows. Prepare the manifest first.")
    if len({s["sample_id"] for s in rows}) != len(rows):
        raise ValueError("Duplicate sample ID")
    if group_unit != "patient" and (dataset != CP or group_unit != "hospital"):
        raise ValueError("Hospital benchmark is specific to the CP mirror")
    identities = {}
    for row in rows:
        key = (row["cohort"], row["patient_id"].strip())
        group = row["split_group"].strip()
        if group_unit == "hospital":
            if key[1] or not group.startswith("hospital-"):
                raise ValueError("Expected a hospital grouping and blank patient ID")
            continue
        if not key[1] or not group or identities.setdefault(key, group) != group:
            raise ValueError("Missing patient ID or inconsistent split group")
    if dataset == EYES:
        # Imported here because the trainer reuses this module's mask decoder.
        from .train_lid_finder import FOLDS, fold_ids, fold_path

        finders = [LidFinder(fold_path(out, k)) for k in range(FOLDS)]
        held_out = fold_ids(len(rows))
    encoder = Encoder() if cnn else None
    if encoder:
        encoder.save(out / "encoder.pt")
    accepted, audit, crops, embeddings, tinted = [], [], [], [], []
    fingerprints = {}
    for i, row in enumerate(rows):
        path = row["image_path"]
        status = {
            "sample_id": row["sample_id"],
            "status": "accepted",
            "method": "",
            "precision": "",
            "iou": "",
        }
        audit.append(status)
        try:
            if dataset == EYES:
                rgb = read_image(path)
                prepared = prepare(rgb, finders[held_out[i]])
                status.update(overlap(row["mask_path"], prepared.lid))
            else:
                prepared = pediatric_roi(load_rgba(path))
            status["method"] = prepared.method
            digest = hashlib.sha256(prepared.image.tobytes()).hexdigest()
            if digest in fingerprints:
                raise ValueError(
                    "Duplicate pixels. Resolve repeated photos and conflicting labels before training."
                )
            fingerprints[digest] = row["split_group"]
            accepted.append(
                {k: row[k] for k in ("sample_id", "split_group", "cohort", "hb_g_dl")}
                | prepared.features
            )
            if dataset == EYES:
                copies = tinted_features(
                    prepared.image, prepared.sclera, prepared.lid, i
                )
                tinted.append([[c[k] for k in prepared.features] for c in copies])
            if encoder:
                crops.append(prepared.crop())
                if len(crops) == 12:
                    embeddings.extend(encoder.embed(crops))
                    crops.clear()
            if not row["hb_g_dl"]:
                status["status"] = "missing_hb"
        except ScreeningError as error:
            status["status"] = error.code
        if (i + 1) % 25 == 0:
            print(f"Processed {i + 1}/{len(rows)}", flush=True)
    close_mesh()
    if crops:
        embeddings.extend(encoder.embed(crops))
    write_rows(out / "quality.csv", audit)
    write_rows(out / "features.csv", accepted)
    if encoder:
        np.save(out / "embeddings.npy", np.array(embeddings))
    if tinted:
        np.save(out / "tinted.npy", np.array(tinted))
    metadata = {
        "pipeline": PIPELINE,
        "group_unit": group_unit,
        "quality": vars(QUALITY),
        "dataset": dataset,
        "hue_cutoff": HUE_CUTOFF,
        "cnn": cnn,
        "tinted": bool(tinted),
        "rows": len(accepted),
        "feature_sha256": hashlib.sha256(
            (out / "features.csv").read_bytes()
        ).hexdigest(),
    }
    (out / "preprocessing.json").write_text(json.dumps(metadata, indent=2))
    print(
        "Accepted", len(accepted), "with Hb", sum(bool(s["hb_g_dl"]) for s in accepted)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=[EYES, CP], default=EYES)
    parser.add_argument(
        "--manifest", type=Path, default=BASE / "datasets" / "manifest.csv"
    )
    parser.add_argument("--no-cnn", action="store_true")
    args = parser.parse_args()
    build(args.manifest, args.dataset, BASE / "results" / args.dataset, not args.no_cnn)
