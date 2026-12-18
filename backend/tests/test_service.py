import base64
import json
from io import BytesIO
from itertools import product

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.anemia import engine
from backend.app.anemia.clinical_rules import screening
from backend.app.anemia.image_quality import ScreeningError
from backend.app.config import MODEL_DIR
from backend.app.main import app
from backend.app.schemas import Answers
from backend.app.training.dataset_loader import ARCHIVE

URL = "/api/anemia/analyze"
ANSWERS = {"iron": False, "pallor": False, "family": False}
CONTEXT = {"patient": {"weeks": "21"}, "answers": ANSWERS}


@pytest.mark.parametrize(
    "weeks,hb,expected",
    [
        (1, 6.9, "red"),
        (13, 7, "yellow"),
        (24, 10.5, "yellow"),
        (32, 11, "green"),
        (0, 7.9, "red"),
        (0, 11.5, "yellow"),
        (0, 12, "green"),
    ],
)
def test_tiers(weeks, hb, expected):
    assert screening(hb, Answers(**ANSWERS), weeks)["severity"] == expected


def test_referral_cutoff_only_widens():
    answers = Answers(**ANSWERS)
    near = screening(11.4, answers, 20, referral_cutoff=11.8)
    assert near["severity"] == "yellow" and near["labs"] == ["CBC"]
    assert not near["metrics"]["ida_thal_flag"]
    assert screening(11.8, answers, 20, referral_cutoff=11.8)["severity"] == "green"
    assert screening(10.9, answers, 20, referral_cutoff=9)["severity"] == "yellow"
    assert screening(11.9, answers, 0, referral_cutoff=11.8)["severity"] == "yellow"
    assert screening(6.9, answers, 20, referral_cutoff=11.8)["severity"] == "red"
    with pytest.raises(ValueError):
        screening(11, answers, 20, referral_cutoff=float("nan"))


@pytest.mark.parametrize("iron,pallor,family", product([False, True], repeat=3))
def test_three_questions(iron, pallor, family):
    answers = Answers(iron=iron, pallor=pallor, family=family)
    result = screening(9.5, answers, 20)
    assert result["metrics"]["ida_thal_flag"] is any((iron, pallor, family))
    assert result["labs"][0] == "CBC"
    if iron or pallor or family:
        assert result["metrics"]["screening_flag"] == "HbE / Thalassemia Screening Flag"
        assert "Hb Electrophoresis / HPLC" in result["labs"]
    else:
        assert "IDA" in result["metrics"]["screening_flag"]
    assert not screening(11, answers, 20)["metrics"]["screening_flag"]


def send(client, content, context=CONTEXT, mime="image/jpeg"):
    return client.post(
        URL,
        files={"media": ("private.jpg", content, mime)},
        data={"context": json.dumps(context)},
    )


def test_form_and_retake(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "PRIVATE_DIR", tmp_path)
    with TestClient(app) as client:
        assert client.post(URL).status_code == 422
        assert send(client, b"bad").status_code == 400
        assert send(client, b"bad", mime="text/plain").status_code == 415
        assert send(client, b"x" * (15 * 1024**2 + 1)).status_code == 413
        for wrong in (
            {},
            dict(CONTEXT, patient={"weeks": 43}),
            dict(CONTEXT, patient={"weeks": False}),
            dict(CONTEXT, answers=dict(ANSWERS, family="false")),
        ):
            assert send(client, b"x", wrong).status_code == 422
        data = BytesIO()
        Image.new("RGB", (450, 450), (135, 140, 140)).save(data, "JPEG")
        error = send(client, data.getvalue())
        assert error.status_code == 422 and error.json()["detail"]["code"] == "blur"
        assert error.headers["cache-control"] == "no-store"
        assert "private.jpg" not in error.text and "metrics" not in error.text
        assert not list(tmp_path.iterdir())


@pytest.mark.skipif(not ARCHIVE.exists(), reason="requires EYES release")
def test_no_live_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "PRIVATE_DIR", tmp_path)

    def missing(sample):
        raise ScreeningError("model_unavailable", "Unavailable", 503)

    monkeypatch.setattr(engine, "estimate", missing)
    with TestClient(app) as client:
        image = next((ARCHIVE / "India" / "1").glob("*.jpg")).read_bytes()
        result = send(client, image)
        assert (
            result.status_code == 503
            and result.json()["detail"]["code"] == "model_unavailable"
        )
        assert "metrics" not in result.json()


@pytest.mark.skipif(
    not ARCHIVE.exists() or not (MODEL_DIR / "model_metadata.json").exists(),
    reason="requires local trained model and EYES release",
)
def test_real_model_api(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "PRIVATE_DIR", tmp_path)
    monkeypatch.delenv("ANEMIA_SAVE_DEBUG", raising=False)
    with TestClient(app) as client:
        path = next((ARCHIVE / "India" / "1").glob("*.jpg"))
        response = send(client, path.read_bytes(), dict(CONTEXT, debug_overlay=True))
        assert response.status_code == 200
        data = response.json()
        assert {"value", "severity", "metrics", "labs", "summary", "action"} <= set(
            data
        )
        assert data["metrics"]["research_only"] is True
        assert isinstance(data["metrics"]["ida_thal_flag"], bool)
        assert data["metrics"]["hb"] > 0 and data["metrics"]["pregnancy_weeks"] == 21
        assert data["metrics"]["hb_mae"] == round(
            json.loads((MODEL_DIR / "model_metadata.json").read_text())["mae"], 2
        )
        cutoff = json.loads((MODEL_DIR / "model_metadata.json").read_text())[
            "screening"
        ]["cutoff"]
        assert data["metrics"]["referral_cutoff"] == max(11, cutoff)
        jpeg = base64.b64decode(data["debug_overlay"].split(",")[1])
        assert Image.open(BytesIO(jpeg)).size == (640, 798)
        assert [p.name for p in tmp_path.glob("*/*")] == ["features.json"]
        monkeypatch.setenv("ANEMIA_SAVE_DEBUG", "1")
        again = engine.analyze_anemia(path, False, False, False, 21)
        assert again["metrics"] == data["metrics"] and again["debug_overlay"] is None
        assert {p.name for p in tmp_path.glob("*/*")} == {
            "features.json",
            "sclera.png",
            "conjunctiva.png",
            "balance.png",
            "overlay.jpg",
        }
