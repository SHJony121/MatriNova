import csv
import json

import numpy as np
import pytest

from backend.app.anemia.image_quality import ScreeningError
from backend.app.anemia.inference import estimate
from backend.app.config import BASE
from backend.app.training.cross_validation import patient_folds, verify
from backend.app.training.dataset_loader import ARCHIVE, EYES, cp_anemic, eyes, number
from backend.app.training.metrics import metrics


def test_grouped_repeated_patients():
    # Splitter unit test only, independent of any learned model.
    groups = np.repeat(np.arange(25).astype(str), 2)
    folds, method = patient_folds(
        np.repeat(np.arange(25), 2), groups, np.array(["A"] * 50)
    )
    assert len(folds) == 5 and "quintiles" in method
    verify(folds, groups)
    with pytest.raises(ValueError, match="leakage"):
        verify([(np.array([0]), np.array([1]))], groups)
    with pytest.raises(ValueError):
        patient_folds(np.ones(4), groups[:4], groups[:4])


def test_invalid_target_and_no_invented_ids(tmp_path):
    assert number("15,1") == 15.1 and number("_") is None
    with pytest.raises(ValueError):
        number("NaN")
    meta = tmp_path / "metadata.csv"
    meta.write_text("IMAGE_ID,Hb\nno-patient-key,\n")
    with pytest.raises(ValueError, match="patient_id"):
        list(cp_anemic(tmp_path, meta))


@pytest.mark.skipif(not ARCHIVE.is_dir(), reason="requires EYES release")
def test_workbooks_and_masks():
    samples = list(eyes(ARCHIVE))
    assert len(samples) == 218 and len({s.split_group for s in samples}) == 218
    assert sum(s.cohort == "India" for s in samples) == 95
    assert [s.sample_id for s in samples if s.hb_g_dl is None] == ["Italy-93"]
    assert all(s.mask_path for s in samples)


def test_missing_or_corrupt_model(tmp_path):
    for bad in (None, "{}"):
        if bad:
            (tmp_path / "model_metadata.json").write_text(bad)
        with pytest.raises(ScreeningError) as exc:
            estimate(None, tmp_path)
        assert exc.value.code == "model_unavailable"


def test_classification_direction_and_single_class():
    m = metrics(np.array([10.0, 11.0, 12.0]), np.array([10.0, 11.0, 12.0]), EYES)
    assert m["classification"]["lt11"]["roc_auc"] == 1
    assert m["classification"]["lt11"]["confusion_matrix"] == [[2, 0], [0, 1]]
    assert m["classification"]["lt7"]["sensitivity"] is None
    assert m["classification"]["lt7"]["roc_auc"] is None


def test_saved_folds_if_present():
    folder = BASE / "results" / EYES
    if not (folder / "comparison.json").exists():
        pytest.skip("requires completed evaluation")
    results = json.loads((folder / "comparison.json").read_text())
    assignments = []
    for name, score in results["oof"].items():
        with (folder / name / "oof.csv").open() as f:
            data = list(csv.DictReader(f))
        mapping = {}
        for row in data:
            assert mapping.setdefault(row["split_group"], row["fold"]) == row["fold"]
        assert len(set(mapping.values())) == 5
        assert len({r["sample_id"] for r in data}) == len(data) == score["n"]
        mae = np.mean(
            [abs(float(r["predicted_hb"]) - float(r["actual_hb"])) for r in data]
        )
        assert mae == pytest.approx(score["mae"])
        assignments.append(mapping)
    assert all(group == assignments[0] for group in assignments)
