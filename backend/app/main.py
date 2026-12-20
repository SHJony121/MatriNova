import asyncio
import logging
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .anemia.roi_extraction import close_mesh
from .api.anemia import router
from .config import MAX_BYTES

log = logging.getLogger("matrinova.anemia")
# Accounts live in the platform service, which decides whether this person may scan.
# Set to "off" only for tests that run this service on its own.
VERIFY_URL = os.getenv("ANEMIA_AUTH_VERIFY_URL", "http://127.0.0.1:8001/api/scan/verify")
MAX_SCANS = max(1, int(os.getenv("MATRINOVA_MAX_SCANS", "2")))
MAX_WAITING = max(0, int(os.getenv("MATRINOVA_MAX_WAITING", "6")))
SCAN_WAIT = float(os.getenv("MATRINOVA_SCAN_WAIT", "20"))
waiting = 0


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.slots = asyncio.Semaphore(MAX_SCANS)
    if VERIFY_URL == "off":
        log.warning("Login check is off; anyone who can reach this service can scan.")
    # trust_env=False: a system proxy must never see the session cookie.
    async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
        app.state.client = client
        yield
    close_mesh()


def refuse(status: int, code: str, message: str, retry: int | None = None) -> JSONResponse:
    headers = {"Retry-After": str(retry)} if retry else None
    return JSONResponse({"detail": {"code": code, "message": message}}, status, headers=headers)


async def check_login(request: Request) -> JSONResponse | None:
    """None when this person may scan. Any doubt, including no answer, is a refusal."""
    if VERIFY_URL == "off":
        return None
    forwarded = {k: request.headers[k] for k in ("cookie", "x-real-ip") if k in request.headers}
    try:
        answer = await app.state.client.get(VERIFY_URL, headers=forwarded)
    except httpx.HTTPError:
        log.exception("Login service did not answer")
        return refuse(503, "login_service", "লগইন যাচাই করা যাচ্ছে না। একটু পরে চেষ্টা করুন। Login service unavailable.")
    if answer.status_code == 200:
        return None
    try:
        return JSONResponse(answer.json(), answer.status_code)
    except ValueError:
        return refuse(503, "login_service", "লগইন যাচাই করা যাচ্ছে না। Login service unavailable.")


async def scan(request: Request, call_next):
    """Check login before the photo is read, then run a safe number of scans at once."""
    global waiting
    if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return refuse(403, "origin", "অনুরোধটি অন্য ওয়েবসাইট থেকে এসেছে। Cross-site request refused.")
    if refusal := await check_login(request):
        return refusal
    busy = "সার্ভার এখন ব্যস্ত। ২০ সেকেন্ড পরে আবার চেষ্টা করুন। Server busy, retry in 20 s."
    slots: asyncio.Semaphore = app.state.slots
    if slots.locked() and waiting >= MAX_WAITING:
        return refuse(503, "busy", busy, 20)
    waiting += 1
    try:
        await asyncio.wait_for(slots.acquire(), SCAN_WAIT)
    except TimeoutError:
        return refuse(503, "busy", busy, 20)
    finally:
        waiting -= 1
    try:
        return await call_next(request)
    finally:
        slots.release()


app = FastAPI(title="MatriNova research screening", lifespan=lifespan)
app.include_router(router)
origins = [o.strip() for o in os.getenv("ANEMIA_ORIGINS", "").split(",") if o.strip()]
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["POST"],
        allow_headers=["Content-Type"],
    )


@app.middleware("http")
async def private_response(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if not size.isdecimal() or len(size) > 12 or int(size) > MAX_BYTES + 65536:
        response = JSONResponse(
            {"detail": {"code": "too_large", "message": "১৫ MB-এর মধ্যে ছবি দিন।"}}, 413
        )
    else:
        is_scan = request.method == "POST" and request.url.path == "/api/anemia/analyze"
        response = await (scan(request, call_next) if is_scan else call_next(request))
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_form(request: Request, exc: RequestValidationError):
    # Never echo multipart values, patient details or filenames in validation errors.
    return JSONResponse(
        {"detail": {"code": "form", "message": "ছবি ও রোগীর তথ্য দিন।"}}, 422
    )
