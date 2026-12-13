import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .anemia.roi_extraction import close_mesh
from .api.anemia import router
from .config import MAX_BYTES


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_mesh()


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
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_form(request: Request, exc: RequestValidationError):
    # Never echo multipart values, patient details or filenames in validation errors.
    return JSONResponse(
        {"detail": {"code": "form", "message": "ছবি ও রোগীর তথ্য দিন।"}}, 422
    )
