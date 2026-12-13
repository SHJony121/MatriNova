"""Check duplicate handling, hospital isolation and the separate fitted model."""

import csv
import json
from hashlib import sha256

import joblib
import numpy as np
import pytest

from backend.app.anemia.embeddings import Encoder
from backend.app.anemia.image_quality import ScreeningError
from backend.app.anemia.inference import estimate
from backend.app.anemia.preprocessing import pediatric_roi
from backend.app.config import BASE
from backend.app.training.cp_mirror import OUT, ROOT, photo_groups
from backend.app.training.cross_validation import hospital_folds
from backend.app.training.dataset_loader import CP
from backend.app.training.evaluate import load_data
from backend.app.training.models import predict
from backend.app.training.prepare_dataset import load_rgba


def test_hospital_grouping():
    groups = np.repeat(
        ["one", "two", "three", "four", "five", "six"], [2, 4, 3, 8, 5, 6]
    )
    splits, method = hospital_folds(groups)
    assert len(splits) == 5 and "hospital" in method
    for train, test in splits:
        assert not set(groups[train]).intersection(groups[test])
    with pytest.raises(ValueError):
        hospital_folds(groups[:6])


@pytest.mark.skipif(not ROOT.is_dir(), reason="local CP mirror required")
def test_shifted_duplicate():
    first = load_rgba(next((ROOT / "Anemic").glob("*.png")))
    shifted = np.pad(first, ((8, 1), (30, 0), (0, 0)))
    ids, _ = photo_groups([first, first.copy(), shifted])
    assert len(set(ids)) == 1


def csv_rows(path):
    with path.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.skipif(
    not (OUT / "comparison.json").exists(), reason="CP benchmark required"
)
def test_hospital_experiment():
    audit = csv_rows(OUT / "photo_audit.csv")
    eligible = {row["sample_id"] for row in audit if row["status"] == "eligible"}
    assert eligible and len(audit) == 710
    assert sum(row["status"] == "missing_image" for row in audit) == 2
    assert all(not row["patient_id"] for row in csv_rows(OUT / "manifest.csv"))
    assert {
        row["photo_group"] for row in audit if row["status"] == "eligible"
    }.isdisjoint(row["photo_group"] for row in audit if row["status"] != "eligible")
    comparison = json.loads((OUT / "comparison.json").read_text())
    assert comparison["group_unit"] == "hospital"
    assignments = []
    for name, score in comparison["oof"].items():
        rows = csv_rows(OUT / name / "oof.csv")
        assert len(rows) == len(eligible) == score["n"]
        assert {row["sample_id"] for row in rows} == eligible
        groups = {}
        for row in rows:
            assert groups.setdefault(row["split_group"], row["fold"]) == row["fold"]
        assert len(set(groups.values())) == 5
        assignments.append(groups)
        error = np.mean(
            [abs(float(row["actual_hb"]) - float(row["predicted_hb"])) for row in rows]
        )
        assert error == pytest.approx(score["mae"])
    assert all(groups == assignments[0] for groups in assignments)
    directory = BASE / "models" / "CP-AnemiC-hospital"
    meta = json.loads((directory / "model_metadata.json").read_text())
    assert meta["model_type"] == comparison["selected"]
    assert meta["datasets"] == [CP] and not meta["cv"]["patient_ids_available"]
    for name, digest in meta["sha256"].items():
        assert sha256((directory / name).read_bytes()).hexdigest() == digest
    _, rows, values, names = load_data(OUT, CP)
    names += [f"embedding_{i}" for i in range(values.shape[1] - len(names))]
    model = joblib.load(directory / "anemia_model.joblib")
    inputs = values[:, [names.index(key) for key in meta["features"]]]
    predictions = predict(model, inputs, meta["model_type"])
    assert np.isfinite(predictions).all() and len(predictions) == len(rows)
    original = csv_rows(OUT / "manifest.csv")[0]
    assert original["sample_id"] == rows[0]["sample_id"]
    eye = pediatric_roi(load_rgba(original["image_path"]))
    features = eye.features.copy()
    if meta["model_type"] in ("cnn", "hybrid"):
        encoder = Encoder(directory / "encoder.pt")
        features.update(
            {f"embedding_{i}": v for i, v in enumerate(encoder.embed([eye.crop()])[0])}
        )
    single = np.array([[features[key] for key in meta["features"]]])
    np.testing.assert_allclose(single[0], inputs[0], rtol=1e-4, atol=1e-5)
    assert predict(model, single, meta["model_type"])[0] == pytest.approx(
        predictions[0], abs=1e-4
    )
    with pytest.raises(ScreeningError) as err:
        estimate(None, directory)
    assert err.value.code == "model_unavailable"
