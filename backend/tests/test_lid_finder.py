import json
import shutil

import numpy as np
import pytest
import torch

from backend.app.anemia.image_quality import ScreeningError
from backend.app.anemia.inference import estimate, load_finder
from backend.app.anemia.lid_finder import FILE, LidFinder, LidNet
from backend.app.config import MODEL_DIR
from backend.app.training.train_lid_finder import FOLDS, fold_ids


def test_outline_matches_any_photo_shape_and_skips_glare(tmp_path):
    torch.save(LidNet().state_dict(), tmp_path / FILE)
    finder = LidFinder(tmp_path / FILE)
    for shape in ((400, 500), (640, 300), (320, 240)):
        p = finder.probability(np.full((*shape, 3), 120, np.uint8))
        assert p.shape == shape and 0 <= p.min() and p.max() <= 1
    finder.probability = lambda eye: np.ones(eye.shape[:2])
    eye = np.full((60, 60, 3), 120, np.uint8)
    eye[20:30, 20:30] = 255
    lid = finder(eye)
    assert lid[10, 10] and not lid[25, 25]
    finder.probability = lambda eye: np.zeros(eye.shape[:2])
    assert not finder(eye).any()


def test_every_person_is_held_out_once():
    ids = fold_ids(218)
    assert set(ids) == set(range(FOLDS)) and np.bincount(ids).min() >= 43
    assert np.array_equal(ids, fold_ids(218))


def test_missing_finder_gives_no_estimate(tmp_path):
    with pytest.raises(ScreeningError) as error:
        load_finder(tmp_path)
    assert error.value.code == "model_unavailable"


@pytest.mark.skipif(not (MODEL_DIR / FILE).exists(), reason="requires trained finder")
def test_changed_finder_is_refused(tmp_path):
    for name in ("anemia_model.joblib", "model_metadata.json", FILE):
        shutil.copyfile(MODEL_DIR / name, tmp_path / name)
    assert FILE in json.loads((tmp_path / "model_metadata.json").read_text())["sha256"]
    with (tmp_path / FILE).open("ab") as f:
        f.write(b"x")
    with pytest.raises(ScreeningError) as error:
        estimate(None, tmp_path)
    assert error.value.code == "model_unavailable"
