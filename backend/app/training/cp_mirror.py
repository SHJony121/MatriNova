"""Audit the CP mirror and build a hospital-held-out research cohort.

The XLSX has no patient identifier. Never populate patient_id from a filename.
Only singleton photo groups qualify. Do not choose a lab value among duplicates.
"""

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial.distance import pdist, squareform

from ..config import BASE
from .dataset_loader import CP, Sample, manifest, number, records, write_rows
from .prepare_dataset import load_rgba

ROOT = BASE.parent / "anemia_resource" / "CP-AnemiC dataset"
OUT = BASE / "results" / "CP-AnemiC-hospital"


@dataclass
class Photo:
    rgb: np.ndarray
    mask: np.ndarray
    gray: np.ndarray
    thumbnail: np.ndarray
    center: np.ndarray
    patch: np.ndarray
    xy: tuple[int, int]
    area: int

    @classmethod
    def from_rgba(cls, rgba):
        mask = rgba[:, :, 3] > 127
        if mask.sum() < 100 or mask.all():
            raise ValueError("Invalid CP alpha mask")
        rgb = rgba[:, :, :3].copy()
        rgb[~mask] = 0
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        distance = cv2.distanceTransform(
            np.pad(mask.astype(np.uint8), 1), cv2.DIST_L2, 5
        )[1:-1, 1:-1]
        y, x = np.unravel_index(distance.argmax(), mask.shape)
        radius = min(10, max(3, int(distance[y, x] * 0.65)))
        x0, y0 = max(0, x - radius), max(0, y - radius)
        patch = gray[y0 : y + radius + 1, x0 : x + radius + 1]
        thumb = cv2.resize(rgb, (32, 32), interpolation=cv2.INTER_AREA)
        return cls(
            rgb,
            mask,
            gray,
            thumb,
            np.median(rgb[mask], axis=0),
            patch,
            (x0, y0),
            int(mask.sum()),
        )


def aligned_match(a: Photo, b: Photo) -> bool:
    """Propose a translation using a central patch, then verify the full overlap."""
    h, w = a.patch.shape
    if b.gray.shape[0] < h or b.gray.shape[1] < w:
        return False
    score, _, (x, y), _ = cv2.minMaxLoc(
        cv2.matchTemplate(b.gray, a.patch, cv2.TM_SQDIFF)
    )
    if score > 100 * w * h:
        return False
    dx, dy = x - a.xy[0], y - a.xy[1]
    left, top = max(0, -dx), max(0, -dy)
    right = min(a.gray.shape[1], b.gray.shape[1] - dx)
    bottom = min(a.gray.shape[0], b.gray.shape[0] - dy)
    sa = np.s_[top:bottom, left:right]
    sb = np.s_[top + dy : bottom + dy, left + dx : right + dx]
    overlap = a.mask[sa] & b.mask[sb]
    if overlap.sum() < 0.5 * min(a.area, b.area):
        return False
    diff = cv2.absdiff(a.rgb[sa], b.rgb[sb])
    error = float(diff[overlap].mean())
    if error <= 1:
        return True
    if error > 5:
        return False
    # Low-contrast tissue can have a similar average color in unrelated crops.
    # Require shared fine texture away from both mask edges for less exact copies.
    core = cv2.erode(overlap.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    if core.sum() < 200:
        return False
    texture = []
    for patch in [a.gray[sa], b.gray[sb]]:
        patch = patch.astype(np.float32)
        texture.append((patch - cv2.GaussianBlur(patch, (0, 0), 1))[core])
    return all(np.std(v) > 0 for v in texture) and np.corrcoef(*texture)[0, 1] >= 0.8


def photo_groups(images: list[np.ndarray]) -> tuple[np.ndarray, dict]:
    """Label-blind grouping of exact, re-encoded and re-cropped copies."""
    unique = {}
    order = []
    photos = []
    for im in images:
        key = (im.shape, sha256(im.tobytes()).digest())
        if key not in unique:
            unique[key] = len(photos)
            photos.append(Photo.from_rgba(im))
        order.append(unique[key])

    thumbs = np.array([p.thumbnail.ravel() for p in photos])
    close = squareform(pdist(thumbs, metric="cityblock")) <= 3 * thumbs.shape[1]
    stats = {
        "decoded_unique": len(photos),
        "after_thumbnail": int(connected_components(close, directed=False)[0]),
    }
    # Compare similar colors first. An accepted match requires spatial alignment
    # across at least half the smaller region, not just similar median color.
    centers = np.stack([p.center for p in photos])
    candidates = squareform(pdist(centers, metric="chebyshev")) <= 32
    for i, j in zip(*np.nonzero(np.triu(candidates & ~close, 1))):
        a, b = photos[i], photos[j]
        if aligned_match(a, b) or aligned_match(b, a):
            close[i, j] = close[j, i] = True
    count, groups = connected_components(close, directed=False)
    stats["photo_groups"] = int(count)
    return groups[order], stats


def curate(root: Path = ROOT, out: Path = OUT) -> Path:
    source = json.loads((root / "source_manifest.json").read_text(encoding="utf8"))
    for name, entry in source["files"].items():
        path = (root / name).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or sha256(path.read_bytes()).hexdigest() != entry["sha256"]
        ):
            raise ValueError("CP mirror hash mismatch")
    paths = sorted(root.glob("*/*.png"))
    images = {path.stem: path for path in paths}
    rows = list(records(root / "Anemia_Data_Collection_Sheet.xlsx"))
    labs = {row["IMAGE_ID"]: row for row in rows}
    if (
        len(images) != len(paths)
        or len(labs) != len(rows)
        or not images.keys() <= labs.keys()
    ):
        raise ValueError("Unmatched or ambiguous image key")
    if {p.relative_to(root).as_posix() for p in paths} != {
        name for name in source["files"] if name.endswith(".png")
    }:
        raise ValueError("Unexpected CP mirror content")

    ids = sorted(images)
    values = {i: number(labs[i]["HB_LEVEL"]) for i in ids}
    for i in ids:
        if values[i] is None or (values[i] < 11) != (images[i].parent.name == "Anemic"):
            raise ValueError("Investigate missing or inconsistent CP lab labels")
        if not labs[i]["HOSPITAL"]:
            raise ValueError("Missing hospital")
    print(f"Checking {len(ids)} CP crops for duplicates...", flush=True)
    groups, stats = photo_groups([load_rgba(images[i]) for i in ids])
    sites = {
        name: f"hospital-{j + 1:02}"
        for j, name in enumerate(
            sorted({str(labs[i]["HOSPITAL"]).strip().casefold() for i in ids})
        )
    }
    pending = {i for i in labs if i not in images}
    audit = [
        {"sample_id": i, "photo_group": "", "status": "missing_image"}
        for i in sorted(pending)
    ]
    keep = []
    for key in np.unique(groups):
        members = [ids[n] for n in np.flatnonzero(groups == key)]
        if len({values[i] for i in members}) > 1:
            status = "conflicting_hb"
        elif len(members) > 1:
            status = "repeated_photo"
        else:
            i = members[0]
            row = labs[i]
            site = sites[str(row["HOSPITAL"]).strip().casefold()]
            status = "eligible"
            keep.append(
                Sample(
                    i,
                    "",
                    CP,
                    "Ghana",
                    str(images[i].resolve()),
                    values[i],
                    int(values[i] < 11),
                    str(row["Age(Months)"]),
                    str(row["GENDER"]),
                    site,
                )
            )
        audit.extend(
            {"sample_id": i, "photo_group": int(key), "status": status} for i in members
        )
    stats.update(
        revision=source["revision"],
        workbook_rows=len(rows),
        image_files=len(paths),
        distinct_file_hashes=len(
            {source["files"][p.relative_to(root).as_posix()]["sha256"] for p in paths}
        ),
        counts=dict(Counter(r["status"] for r in audit)),
        hospitals=len({s.split_group for s in keep}),
        conflicting_groups=len(
            {r["photo_group"] for r in audit if r["status"] == "conflicting_hb"}
        ),
        eligible_lt11=sum(s.anemia_label for s in keep),
        patient_ids_available=False,
    )
    out.mkdir(parents=True, exist_ok=True)
    write_rows(out / "photo_audit.csv", audit)
    (out / "audit.json").write_text(json.dumps(stats, indent=2), encoding="utf8")
    manifest(keep, out / "manifest.csv")
    print(json.dumps(stats, indent=2), flush=True)
    return out / "manifest.csv"


def save_lightgbm_reference(out: Path = OUT) -> None:
    """Keep a full-data refit of the existing model family for research comparison."""
    from lightgbm import Booster

    from .evaluate import load_data, save_json
    from .models import estimator

    config, rows, matrix, features = load_data(out, CP)
    if config.get("group_unit") != "hospital":
        raise ValueError("Expected hospital benchmark")
    x = matrix[:, : len(features)]
    y = np.array([float(r["hb_g_dl"]) for r in rows])
    fitted = estimator("lightgbm").fit(x, y, feature_name=features)
    folder = out / "lightgbm"
    path = folder / "pediatric_lightgbm.txt"
    fitted.booster_.save_model(str(path))
    restored = Booster(model_file=str(path))
    np.testing.assert_allclose(
        restored.predict(x, num_threads=1), fitted.booster_.predict(x, num_threads=1)
    )
    save_json(
        folder / "reference_metadata.json",
        {
            "model_type": "lightgbm",
            "dataset": CP,
            "population": "Ghana, pediatric",
            "purpose": "Research comparison only",
            "maternal_validation": False,
            "features": features,
            "training": fitted.get_params(),
            "preprocessing": config,
            "sha256": sha256(path.read_bytes()).hexdigest(),
            "held_out_hospitals": json.loads((folder / "metrics.json").read_text())[
                "all"
            ]["oof"],
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    path = curate()
    if not args.audit_only:
        from .evaluate import run
        from .models import ABLATIONS, CANDIDATES, TINT_TRAINED
        from .prepare_dataset import build

        build(path, CP, OUT, group_unit="hospital")
        run(
            CP,
            [*ABLATIONS, *(m for m in CANDIDATES if m not in TINT_TRAINED)],
            True,
            root=OUT,
        )
        save_lightgbm_reference()
