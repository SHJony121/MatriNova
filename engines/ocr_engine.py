"""Lab medical report OCR extraction for MatriNova (images + PDFs).

Extracts candidate lab values (Hemoglobin, HbA1c, Fasting Glucose, 2h OGTT,
Respiratory Rate) and returns them strictly for user verification before saving.
Never persists uploaded report files to disk.
"""

from __future__ import annotations

import io
import re
from functools import lru_cache
from typing import Any

import numpy as np
from PIL import Image, ImageOps


@lru_cache(maxsize=1)
def _rapid_ocr():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _ocr_image_array(rgb: np.ndarray) -> tuple[str, str]:
    try:
        ocr = _rapid_ocr()
        result, _ = ocr(rgb)
        if result:
            text = "\n".join(str(item[1]) for item in result if len(item) >= 2)
            return text, "rapidocr-onnxruntime"
        return "", "rapidocr-onnxruntime"
    except Exception:
        pass
    try:
        import pytesseract

        text = pytesseract.image_to_string(Image.fromarray(rgb))
        return text, "pytesseract"
    except Exception:
        return "", "unavailable"


def _extract_text_from_pdf(data: bytes) -> tuple[str, str]:
    text_chunks: list[str] = []
    try:
        import pymupdf  # type: ignore

        with pymupdf.open(stream=data, filetype="pdf") as doc:
            for page in doc[:3]:
                txt = page.get_text("text") or ""
                if txt.strip():
                    text_chunks.append(txt)
            if text_chunks:
                return "\n".join(text_chunks), "pymupdf-text"
            if len(doc) > 0:
                pix = doc[0].get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                ocr_txt, engine = _ocr_image_array(np.array(img))
                return ocr_txt, f"pdf+{engine}"
    except Exception:
        pass

    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        for page in reader.pages[:3]:
            txt = page.extract_text() or ""
            if txt.strip():
                text_chunks.append(txt)
        if text_chunks:
            return "\n".join(text_chunks), "pypdf-text"
    except Exception:
        pass

    return "", "pdf-unavailable"


def _first_float(patterns: list[str], text: str, lo: float, hi: float) -> float | None:
    for pat in patterns:
        for match in re.finditer(pat, text, flags=re.IGNORECASE):
            try:
                val = float(match.group(1).replace(",", "."))
                if lo <= val <= hi:
                    return round(val, 2)
            except (ValueError, IndexError):
                continue
    return None


def parse_lab_values(text: str) -> dict[str, Any]:
    """Conservatively parse clinical metrics from OCR or PDF text."""
    extracted: dict[str, Any] = {}

    hb = _first_float(
        [
            r"(?:hemoglobin|haemoglobin|\bhgb\b|\bhb\b)[^0-9\n]{0,24}(\d{1,2}(?:[.,]\d{1,2})?)",
        ],
        text,
        2.0,
        25.0,
    )
    if hb is not None:
        extracted["hb"] = hb

    hba1c = _first_float(
        [
            r"(?:hba1c|hb\s*a1c|a1c|glycated\s+hemoglobin)[^0-9\n]{0,24}(\d{1,2}(?:[.,]\d{1,2})?)",
        ],
        text,
        3.0,
        20.0,
    )
    if hba1c is not None:
        extracted["hba1c"] = hba1c

    fasting = _first_float(
        [
            r"(?:fasting\s*(?:blood\s*)?(?:glucose|sugar)|fbg|fbs)[^0-9\n]{0,24}(\d{1,3}(?:[.,]\d{1,2})?)",
        ],
        text,
        2.0,
        600.0,
    )
    if fasting is not None:
        extracted["fastingGlucose"] = fasting

    ogtt2h = _first_float(
        [
            r"(?:ogtt(?:\s*2\s*h(?:our|r)?)?|2\s*h(?:our|r)?\s*(?:glucose|sugar|pp)|post\s*glucose)\s*[:=\-]?\s*(\d{1,3}(?:[.,]\d{1,2})?)(?!\s*(?:h|hr|hour|g)\b)",
        ],
        text,
        2.0,
        600.0,
    )
    if ogtt2h is not None:
        extracted["ogtt2h"] = ogtt2h

    rr = _first_float(
        [
            r"(?:respiratory\s*rate|\brr\b|breaths?\s*/\s*min|bpm)[^0-9\n]{0,20}(\d{1,3}(?:[.,]\d{1,2})?)",
        ],
        text,
        8.0,
        120.0,
    )
    if rr is not None:
        extracted["respiratoryRate"] = round(rr)

    date_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    if date_match:
        extracted["testedAt"] = date_match.group(1)

    if hb is not None and hba1c is None and ogtt2h is None:
        extracted["testName"] = "CBC / Hemoglobin"
    elif ogtt2h is not None:
        extracted["testName"] = "75g OGTT"
    elif hba1c is not None:
        extracted["testName"] = "HbA1c"
    elif fasting is not None:
        extracted["testName"] = "Fasting Blood Glucose"
    elif rr is not None:
        extracted["testName"] = "Clinical Respiratory Exam"

    return extracted


def extract_lab_report(file_bytes: bytes, mime: str, filename: str = "") -> dict[str, Any]:
    """Extract lab fields from an uploaded JPEG/PNG/WebP/PDF in memory."""
    mime_lower = (mime or "").lower()
    is_pdf = mime_lower == "application/pdf" or filename.lower().endswith(".pdf")

    if is_pdf:
        raw_text, engine = _extract_text_from_pdf(file_bytes)
    elif mime_lower in {"image/jpeg", "image/png", "image/webp"}:
        try:
            with Image.open(io.BytesIO(file_bytes)) as im:
                rgb = np.array(ImageOps.exif_transpose(im).convert("RGB"))
        except Exception as exc:
            raise ValueError("সঠিক ছবি পড়া যায়নি।") from exc
        raw_text, engine = _ocr_image_array(rgb)
    else:
        raise ValueError("JPEG, PNG, WebP ছবি অথবা PDF রিপোর্ট দিন।")

    extracted = parse_lab_values(raw_text)
    return {
        "extracted": extracted,
        "raw_text_preview": raw_text[:800].strip(),
        "engine": engine,
        "needs_verification": True,
    }
