"""HTTP contract tests for `engines/api.py` (Engines 2 and 3)."""

from __future__ import annotations

import json
import pathlib
import sys

import cv2
import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from engines import api, video_timing
from test_breathing_engine import _generate_synthetic_infant_video
from test_ppg_engine import _synthesize_ppg_video

ANSWERS = {"age": 36, "bmi": "high", "pregnant": False, "family": True}


pytestmark = pytest.mark.usefixtures("as_worker")


@pytest.fixture(scope="module")
def client():
    with TestClient(api.app) as c:
        yield c


@pytest.fixture(scope="module")
def videos(tmp_path_factory):
    d = tmp_path_factory.mktemp("api")
    return {
        "pulse": _synthesize_ppg_video(d / "p.mp4", hr_bpm=88, rmssd_target_ms=10, stiff=True),
        "dark": _synthesize_ppg_video(d / "d.mp4", dark_no_finger=True),
        "breath": _generate_synthetic_infant_video(d / "b.mp4", bpm=55.0),
    }


def post(client, module, video, context, mime="video/mp4"):
    data = video.read_bytes() if isinstance(video, pathlib.Path) else video
    return client.post(
        f"/api/{module}/analyze",
        files={"media": ("capture", data, mime)},
        data={"context": json.dumps(context)},
    )


def test_ppg_reading_and_referral_rule(client, videos):
    r = post(client, "ppg", videos["pulse"], {"answers": ANSWERS})
    assert r.status_code == 200, r.text
    body = r.json()
    assert abs(body["metrics"]["hr"] - 88) <= 3
    assert body["severity"] in ("yellow", "red")
    assert body["labs"] == ["HbA1c / 75g OGTT"]
    assert set(body) == {"severity", "value", "summary", "action", "labs", "metrics"}
    assert "ডায়াবেটিস" in body["summary"]
    assert r.headers["cache-control"] == "no-store"

    flagged = post(
        client, "ppg", videos["pulse"], {"answers": {**ANSWERS, "anemia_or_hbe": True}}
    ).json()
    assert flagged["labs"] == ["75g OGTT"]
    assert "HbA1c নির্ভরযোগ্য নয়" in flagged["action"]


def test_breathing_uses_infant_age(client, videos):
    old = post(client, "breathing", videos["breath"], {"patient": {"babyMonths": 4}}).json()
    assert abs(old["metrics"]["rr"] - 55) <= 2
    assert (old["metrics"]["threshold"], old["severity"]) == (50, "yellow")
    young = post(client, "breathing", videos["breath"], {"patient": {"babyMonths": 1}}).json()
    assert (young["metrics"]["threshold"], young["severity"]) == (60, "green")


def test_unusable_captures_return_errors_not_readings(client, videos):
    r = post(client, "ppg", videos["dark"], {"answers": ANSWERS})
    assert (r.status_code, r.json()["detail"]["code"]) == (422, "quality")
    r = post(client, "breathing", b"not a video", {"patient": {"babyMonths": 4}})
    assert (r.status_code, r.json()["detail"]["code"]) == (422, "video")
    r = post(client, "breathing", b"x", {"patient": {"babyMonths": 4}}, "image/png")
    assert r.status_code == 415


@pytest.mark.parametrize(
    "module,context",
    [
        ("ppg", {"answers": {"age": 30}}),
        ("ppg", {"answers": {**ANSWERS, "pregnant": "yes"}}),
        ("breathing", {"patient": {"babyMonths": 60}}),
        ("breathing", {}),
    ],
)
def test_invalid_context(client, module, context):
    r = post(client, module, b"x", context)
    assert (r.status_code, r.json()["detail"]["code"]) == (422, "context")


class FakeCapture:
    """A MediaRecorder-style file: 1000 fps header, real timing only in timestamps."""

    def __init__(self, step_ms, frames=300):
        self.step, self.frames, self.i = step_ms, frames, -1

    def get(self, prop):
        return 1000.0 if prop == cv2.CAP_PROP_FPS else max(self.i, 0) * self.step

    def grab(self):
        self.i += 1
        return self.i < self.frames

    def release(self):
        pass


def test_frame_rate_comes_from_timestamps(monkeypatch):
    monkeypatch.setattr(video_timing.cv2, "VideoCapture", lambda _: FakeCapture(50.0))
    assert video_timing.measured_fps("x", 5, 120) == pytest.approx(20.0)
    # Without timestamps the rate is unknown: refuse rather than assume 30 fps.
    monkeypatch.setattr(video_timing.cv2, "VideoCapture", lambda _: FakeCapture(0.0))
    with pytest.raises(ValueError):
        video_timing.measured_fps("x", 5, 120)
