"""Train, audit and compare on identical grouped folds. Refit only after selection."""

import argparse
import csv
import hashlib
import json
import shutil
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np

from ..anemia.lid_finder import FILE
from ..config import BASE, HUE_CUTOFF, PIPELINE, QUALITY
from .cross_validation import hospital_folds, patient_folds
from .dataset_loader import CP, EYES, write_rows
from .metrics import metrics, plots, summary
from .models import ABLATIONS, CANDIDATES, TINT_TRAINED, columns, fit, predict
from .screening_cutoff import best, held_out, repeated_error, validate


def save_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, allow_nan=False, default=str), encoding="utf8"
    )


def load_data(root: Path, dataset: str):
    config = json.loads((root / "preprocessing.json").read_text())
    source = root / "features.csv"
    if (
        config["pipeline"] != PIPELINE
        or config["quality"] != vars(QUALITY)
        or config["hue_cutoff"] != HUE_CUTOFF
        or config["dataset"] != dataset
        or config["feature_sha256"] != hashlib.sha256(source.read_bytes()).hexdigest()
    ):
        raise ValueError("Preprocessing changed. Run prepare_dataset again.")
    with source.open() as f:
        rows = list(csv.DictReader(f))
    features = list(rows[0])[4:]
    valid = np.array([bool(r["hb_g_dl"]) for r in rows])
    matrix = np.array([[float(row[k]) for k in features] for row in rows])
    if config["cnn"]:
        emb = np.load(root / "embeddings.npy", allow_pickle=False)
        matrix = np.column_stack([matrix, emb])
    if not np.isfinite(matrix).all():
        raise ValueError("Nonfinite inputs")
    return config, [r for r in rows if r["hb_g_dl"]], matrix[valid], features


def load_tinted(root: Path, features: list[str]) -> np.ndarray:
    """Simulated-light copies, shaped people x copies x features."""
    with (root / "features.csv").open() as f:
        valid = np.array([bool(r["hb_g_dl"]) for r in csv.DictReader(f)])
    tinted = np.load(root / "tinted.npy", allow_pickle=False)
    if tinted.shape[::2] != (len(valid), len(features)):
        raise ValueError("Simulated light changed. Run prepare_dataset again.")
    if not np.isfinite(tinted).all():
        raise ValueError("Nonfinite inputs")
    return tinted[valid]


def run(dataset: str, models: list[str], select: bool, *, root: Path | None = None):
    root = root or BASE / "results" / dataset
    config, rows, matrix, features = load_data(root, dataset)
    dim = matrix.shape[1] - len(features)
    tinted = load_tinted(root, features) if config.get("tinted") else None
    names = features + [f"embedding_{i}" for i in range(dim)]
    y = np.array([float(r["hb_g_dl"]) for r in rows])
    groups = np.array([r["split_group"] for r in rows])
    cohorts = np.array([r["cohort"] for r in rows])
    group_unit = config.get("group_unit", "patient")
    if group_unit == "hospital" and dataset == CP:
        folds, method = hospital_folds(groups)
    elif group_unit == "patient":
        folds, method = patient_folds(y, groups, cohorts)
    else:
        raise ValueError("Invalid group type")
    fold_id = np.zeros(len(rows), int)
    audit = []
    for i, (train, test) in enumerate(folds, 1):
        fold_id[test] = i
        audit.append(
            {
                "fold": i,
                "train_groups": len(set(groups[train])),
                "test_groups": len(set(groups[test])),
                "shared_groups": len(set(groups[train]) & set(groups[test])),
            }
        )
    save_json(
        root / "leakage.json",
        {
            "method": method,
            "group_unit": group_unit,
            "patient_ids_available": group_unit == "patient",
            "folds": audit,
            "test_appearances_per_row": 1,
        },
    )
    if dataset == CP:
        median_hb = np.empty_like(y)
        for train, test in folds:
            median_hb[test] = np.median(y[train])
        save_json(
            root / "training_median_baseline.json", metrics(y, median_hb, dataset)
        )
    scores, light_mae, repeated = {}, {}, {}
    for name in models:
        out = root / name
        out.mkdir(exist_ok=True)
        selected = columns(name, features, dim)
        index = [names.index(k) for k in selected]
        x = matrix[:, index]
        # Frozen embeddings have no simulated-light copies.
        light = (
            tinted[:, :, index]
            if tinted is not None and max(index) < len(features)
            else None
        )
        pred = np.full(len(y), np.nan)
        log = []
        for i, (train, test) in enumerate(folds, 1):
            fitted = fit(
                name, x[train], y[train], None if light is None else light[train]
            )
            pred[test] = predict(fitted, x[test], name)
            log.append(
                {
                    "fold": i,
                    "train_n": len(train),
                    "test_n": len(test),
                    "mae": float(np.abs(pred[test] - y[test]).mean()),
                }
            )
        if not np.isfinite(pred).all():
            raise ValueError("Missing held-out estimates")
        write_rows(out / "training_log.csv", log)
        oof = [
            {
                "sample_id": r["sample_id"],
                "split_group": r["split_group"],
                "cohort": r["cohort"],
                "fold": int(fold_id[i]),
                "actual_hb": y[i],
                "predicted_hb": pred[i],
            }
            for i, r in enumerate(rows)
        ]
        write_rows(out / "oof.csv", oof)
        results = {}
        for cohort in ["all", *(sorted(set(cohorts)) if len(set(cohorts)) > 1 else [])]:
            mask = cohorts == cohort if cohort != "all" else np.ones(len(y), bool)
            fold_metrics = {
                str(i): metrics(
                    y[mask & (fold_id == i)], pred[mask & (fold_id == i)], dataset
                )
                for i in range(1, 6)
                if np.any(mask & (fold_id == i))
            }
            results[cohort] = {
                "oof": metrics(y[mask], pred[mask], dataset),
                "folds": fold_metrics,
                "fold_summary": summary(list(fold_metrics.values())),
            }
            if mask.sum() > 1:
                plots(
                    y[mask],
                    pred[mask],
                    dataset,
                    out / f"{cohort}.png",
                    name
                    + " / "
                    + ("held-out hospitals" if group_unit == "hospital" else cohort),
                )
        save_json(out / "metrics.json", results)
        # Separate transport test. Country-held-out performance never selects the winner.
        if dataset == EYES and len(set(cohorts)) == 2:
            transfer = {}
            for country in sorted(set(cohorts)):
                test = cohorts == country
                if set(groups[test]) & set(groups[~test]):
                    raise ValueError("Patient crosses cohorts")
                trained = fit(
                    name, x[~test], y[~test], None if light is None else light[~test]
                )
                transfer[country] = metrics(
                    y[test], predict(trained, x[test], name), dataset
                )
            save_json(out / "held_out_country.json", transfer)
        score = results["all"]["oof"]
        scores[name] = score
        if light is not None:
            estimates = held_out(name, x, light, y, folds)
            light_mae[name] = float(np.abs(estimates - y[:, None]).mean())
            if select and name in CANDIDATES:
                repeated[name] = repeated_error(name, x, light, y, groups, cohorts)
        print(
            name,
            "MAE",
            round(score["mae"], 4),
            "RMSE",
            round(score["rmse"], 4),
            "MAE across light",
            round(light_mae[name], 4) if name in light_mae else "n/a",
            flush=True,
        )

    if not select:
        return
    # One LED lit every EYES photo. Phones will not, so count normal and simulated
    # light equally whenever those copies exist.
    winner = (
        best(repeated)
        if repeated
        else min((m for m in CANDIDATES if m in scores), key=lambda m: scores[m]["mae"])
    )
    save_json(
        root / "comparison.json",
        {
            "selected": winner,
            "group_unit": group_unit,
            "oof": scores,
            "mae_across_light": light_mae,
            "repeated_splits": repeated,
        },
    )
    selected = columns(winner, features, dim)
    index = [names.index(k) for k in selected]
    x = matrix[:, index]
    light = tinted[:, :, index] if winner in light_mae else None
    model = fit(winner, x, y, light)
    screening = (
        validate(winner, x, light, y, groups, cohorts, folds)
        if light is not None
        else None
    )
    directory = BASE / "models"
    # The live service also checks the preprocessing dataset before loading.
    if dataset == CP:
        directory = directory / f"CP-AnemiC-{group_unit}"
    directory.mkdir(exist_ok=True, parents=True)
    joblib.dump(model, directory / "anemia_model.joblib")
    files = ["anemia_model.joblib"] + ([FILE] if dataset == EYES else [])
    if winner in ("cnn", "hybrid"):
        shutil.copyfile(root / "encoder.pt", directory / "encoder.pt")
        files.append("encoder.pt")
    meta = {
        "model_type": winner,
        "version": ("pediatric-" if dataset == CP else "")
        + f"{PIPELINE}-{winner}-"
        + config["feature_sha256"][:12],
        "datasets": [dataset],
        "population": "Ghana, pediatric"
        if dataset == CP
        else "India and Italy, pregnancy status unknown",
        "maternal_validation": False,
        "research_only": True,
        "formats": ["presegmented RGBA PNG"]
        if dataset == CP
        else ["image/jpeg", "image/webp", "image/png"],
        "features": selected,
        "preprocessing": config,
        "training": model.get_params(),
        "packages": {
            p: version(p)
            for p in (
                "scikit-learn",
                "numpy",
                "lightgbm",
                "torch",
                "torchvision",
                "mediapipe",
                "opencv-contrib-python",
                "scipy",
                "Pillow",
            )
        },
        "cv": {
            "method": method,
            "group_unit": group_unit,
            "patient_ids_available": group_unit == "patient",
            "folds": audit,
            "selection": "mean of normal-light and simulated-light MAE over ten random splits, "
            "ties within 0.03 g/dL settled by AUC"
            if repeated
            else "minimum pooled out-of-fold MAE",
            "simulated_light_training": winner in TINT_TRAINED and light is not None,
            "mae_across_light": light_mae,
            "repeated_splits": repeated,
            "candidates": {k: v["mae"] for k, v in scores.items()},
        },
        "mae": scores[winner]["mae"],
        "metrics": scores[winner],
        "screening": screening,
        "sha256": {
            f: hashlib.sha256((directory / f).read_bytes()).hexdigest() for f in files
        },
    }
    save_json(directory / "model_metadata.json", meta)
    print("Selected", winner)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=[EYES, CP], default=EYES)
    parser.add_argument(
        "--model", choices=CANDIDATES, help="Benchmark one candidate without promotion"
    )
    parser.add_argument("--classical-only", action="store_true")
    args = parser.parse_args()
    models = [*ABLATIONS, "ridge", "lightgbm"]
    if args.dataset == EYES:
        models.extend(TINT_TRAINED)
    if not args.classical_only:
        models.extend(["cnn", "hybrid"])
    run(args.dataset, [args.model] if args.model else models, not args.model)


if __name__ == "__main__":
    main()
