"""Tests for POST /api/ocr/lab-report and lab value parsing."""

from __future__ import annotations

import io
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines import api
from engines.ocr_engine import parse_lab_values


pytestmark = pytest.mark.usefixtures("as_worker")


@pytest.fixture(scope="module")
def client():
    with TestClient(api.app) as c:
        yield c


def test_parse_lab_values_extracts_hb_and_ogtt():
    txt = """
    Dhaka Diagnostic Lab
    Date: 2026-12-18
    Hemoglobin (Hb): 9.9 g/dL
    HbA1c: 5.7 %
    Fasting Glucose: 5.4 mmol/L
    75g OGTT 2h: 8.6 mmol/L
    """
    parsed = parse_lab_values(txt)
    assert parsed["hb"] == 9.9
    assert parsed["hba1c"] == 5.7
    assert parsed["fastingGlucose"] == 5.4
    assert parsed["ogtt2h"] == 8.6
    assert parsed["testedAt"] == "2026-12-18"


def test_ocr_endpoint_accepts_pdf_and_image_and_rejects_bad_types(client):
    pymupdf = pytest.importorskip("pymupdf", reason="optional OCR dependency (pip install pymupdf)")

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "MatriNova Lab\nHemoglobin: 10.4 g/dL\nDate: 2026-12-18")
    pdf_bytes = doc.tobytes()
    doc.close()

    r = client.post(
        "/api/ocr/lab-report",
        files={"media": ("cbc.pdf", pdf_bytes, "application/pdf")},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["needs_verification"] is True
    assert body["extracted"]["hb"] == 10.4
    assert body["extracted"]["testedAt"] == "2026-12-18"

    img = Image.new("RGB", (500, 180), "white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 40), "Hemoglobin: 10.1 g/dL", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    r_img = client.post(
        "/api/ocr/lab-report",
        files={"media": ("report.png", buf.getvalue(), "image/png")},
    )
    assert r_img.status_code == 200, r_img.text
    assert r_img.json()["needs_verification"] is True

    r_bad = client.post(
        "/api/ocr/lab-report",
        files={"media": ("bad.txt", b"hello", "text/plain")},
    )
    assert r_bad.status_code == 415

    r_big = client.post(
        "/api/ocr/lab-report",
        files={"media": ("big.png", b"x" * (15 * 1024 * 1024 + 10), "image/png")},
    )
    assert r_big.status_code == 413
