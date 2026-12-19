"""HTTP service for Engine 2 (fingertip PPG) and Engine 3 (infant breathing).

Runs apart from the anemia service: MediaPipe there needs NumPy 1.x, these engines 2.x.

    python -m uvicorn engines.api:app --host 127.0.0.1 --port 8001
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Callable, Literal, TypeVar

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, ValidationError

from engines.breathing_engine import analyze_breathing
from engines.ocr_engine import extract_lab_report
from engines.papagei_embedder import load_papagei_s
from engines.platform_api import router as platform_router
from engines.ppg_engine import _load_bundle, analyze_ppg

log = logging.getLogger("matrinova.engines")
MAX_BYTES = 100 * 1024**2  # Same limit as the upload control in CaptureSession.tsx


class PpgAnswers(BaseModel):
    age: float = Field(ge=10, le=100)
    bmi: Literal["normal", "elevated", "high", "unknown"]
    pregnant: StrictBool
    family: StrictBool
    anemia_or_hbe: StrictBool = False


class PpgContext(BaseModel):
    answers: PpgAnswers


class Infant(BaseModel):
    babyMonths: float = Field(ge=0, le=59)


class BreathingContext(BaseModel):
    patient: Infant


class Screening(BaseModel):
    severity: Literal["red", "yellow", "green"]
    value: str
    summary: str
    action: str
    labs: list[str]
    metrics: dict[str, int | float | str]


ContextT = TypeVar("ContextT", bound=BaseModel)


def fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load both models now so the first scan does not risk the client's 45 s timeout.
    _load_bundle()
    load_papagei_s()
    yield


app = FastAPI(title="MatriNova PPG and breathing engines", lifespan=lifespan)
origins = [o.strip() for o in os.getenv("ENGINE_ORIGINS", "").split(",") if o.strip()]
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", "X-Supervisor-Pin"],
    )

# Care-continuity platform: /api/sync, /api/vouchers, /api/supervisor (SQLite).
app.include_router(platform_router)


@app.middleware("http")
async def private_response(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if not size.isdecimal() or len(size) > 12 or int(size) > MAX_BYTES + 65536:
        response = JSONResponse(
            {"detail": {"code": "too_large", "message": "১০০ MB-এর মধ্যে ভিডিও দিন।"}}, 413
        )
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_form(request: Request, exc: RequestValidationError):
    # Never echo multipart values or patient details in validation errors.
    return JSONResponse(
        {"detail": {"code": "form", "message": "ভিডিও ও রোগীর তথ্য দিন।"}}, 422
    )


def parse(model: type[ContextT], context: str) -> ContextT:
    try:
        if len(context) > 16384:
            raise ValueError("context too long")
        return model.model_validate_json(context)
    except (ValidationError, ValueError) as exc:
        raise fail(422, "context", "রোগীর তথ্য যাচাই করুন।") from exc


def run(media: UploadFile, engine: Callable[[str], dict[str, Any]]) -> dict[str, Any]:
    """Run an engine on a temporary copy of the video, which is always deleted."""
    if not (media.content_type or "").startswith("video/"):
        raise fail(415, "format", "একটি সঠিক ভিডিও দিন।")
    with tempfile.TemporaryDirectory(prefix="matrinova-") as folder:
        path = Path(folder) / "capture"
        with path.open("wb") as out:
            shutil.copyfileobj(media.file, out)
        if path.stat().st_size > MAX_BYTES:
            raise fail(413, "too_large", "১০০ MB-এর মধ্যে ভিডিও দিন।")
        try:
            return engine(str(path))
        except ValueError as exc:
            # Unreadable, too short, or no trustworthy frame rate.
            raise fail(
                422, "video", "ভিডিওটি পড়া যায়নি বা খুব ছোট। ৩০ সেকেন্ডের ভিডিও আবার দিন।"
            ) from exc
        except Exception as exc:
            log.exception("Engine failure")
            raise fail(
                503, "engine", "বিশ্লেষণ করা যায়নি। কোনো ফল নির্ণয় হয়নি।"
            ) from exc


PPG_SUMMARY = {
    "Low": "পালস সংকেতে ডায়াবেটিসের ঝুঁকি কম দেখা গেছে",
    "Moderate": "ডায়াবেটিসের মাঝারি ঝুঁকির সংকেত",
    "High": "ডায়াবেটিসের উচ্চ ঝুঁকির সংকেত",
}


def ppg_action(tier: str, pregnant: bool, anemia_or_hbe: bool) -> str:
    """Bengali wording of the engine's own referral rule, which the app reads aloud."""
    if tier == "Low":
        return (
            "নিয়মিত গর্ভকালীন সেবা চালিয়ে যান। ২৪–২৮ সপ্তাহে 75g OGTT পরীক্ষা করান।"
            if pregnant
            else "নিয়মিত স্বাস্থ্য পরীক্ষা চালিয়ে যান এবং পরবর্তী সাক্ষাতে আবার স্ক্রিনিং করুন।"
        )
    ogtt_only = pregnant or anemia_or_hbe
    test = "75g OGTT" if ogtt_only else "HbA1c বা 75g OGTT"
    action = (
        f"দ্রুত স্বাস্থ্যকেন্দ্রে গিয়ে {test} পরীক্ষায় নিশ্চিত করুন।"
        if tier == "High"
        else f"পরবর্তী সাক্ষাতে {test} পরীক্ষা করান।"
    )
    if ogtt_only:
        action += " গর্ভাবস্থা, রক্তস্বল্পতা বা HbE থাকলে HbA1c নির্ভরযোগ্য নয়।"
    return action


# Plain `def` endpoints: FastAPI runs this CPU-bound work in its thread pool.
@app.post("/api/ppg/analyze", response_model=Screening)
def ppg(media: Annotated[UploadFile, File()], context: Annotated[str, Form()]):
    answers = parse(PpgContext, context).answers
    result = run(
        media,
        lambda path: analyze_ppg(
            path,
            age=answers.age,
            bmi_class=answers.bmi,
            is_pregnant=answers.pregnant,
            family_diabetes=answers.family,
            anemia_or_hbe_flag=answers.anemia_or_hbe,
        ),
    )
    tier = result["metrics"]["risk"]
    if tier == "Retake":
        # A rejected capture is not a reading and must not be saved as one.
        raise fail(
            422,
            "quality",
            "পালস সংকেত স্পষ্ট নয়। ক্যামেরা ও ফ্ল্যাশ আঙুলে আলতো করে ঢেকে ৩০ সেকেন্ড স্থির রাখুন।",
        )
    return {
        **result,
        "summary": PPG_SUMMARY[tier],
        "action": ppg_action(tier, answers.pregnant, answers.anemia_or_hbe),
    }


@app.post("/api/breathing/analyze", response_model=Screening)
def breathing(media: Annotated[UploadFile, File()], context: Annotated[str, Form()]):
    months = parse(BreathingContext, context).patient.babyMonths
    result = run(media, lambda path: analyze_breathing(path, baby_age_months=months))
    if result["value"] == "Retake Needed":
        raise fail(422, "quality", f"{result['summary']}। {result['action']}")
    return result


OCR_MAX_BYTES = 15 * 1024**2
OCR_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}


@app.post("/api/ocr/lab-report")
def ocr_lab_report(media: Annotated[UploadFile, File()]):
    ctype = (media.content_type or "").lower()
    if ctype not in OCR_ALLOWED_TYPES:
        raise fail(415, "format", "JPEG, PNG, WebP ছবি বা PDF রিপোর্ট দিন।")
    data = media.file.read(OCR_MAX_BYTES + 1)
    if not data:
        raise fail(422, "empty", "খালি ফাইল দেওয়া হয়েছে।")
    if len(data) > OCR_MAX_BYTES:
        raise fail(413, "too_large", "১৫ MB-এর মধ্যে ল্যাব রিপোর্ট দিন।")
    try:
        return extract_lab_report(data, ctype, media.filename or "")
    except ValueError as exc:
        raise fail(422, "ocr", str(exc)) from exc
    except Exception as exc:
        log.exception("Lab OCR failure")
        raise fail(503, "ocr_engine", "রিপোর্ট পড়া যায়নি। হাতে লিখে মান দিন।") from exc
