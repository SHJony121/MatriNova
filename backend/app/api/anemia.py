from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from ..anemia.engine import analyze_anemia
from ..anemia.image_quality import ScreeningError
from ..config import MAX_BYTES
from ..schemas import Context, Screening

router = APIRouter()
ALLOWED_IMAGE_MIMES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
    "image/heic-sequence",
    "image/heif-sequence",
}
ALLOWED_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif")


@router.get("/api/anemia/health")
def health():
    return {"status": "ok"}


@router.post("/api/anemia/analyze", response_model=Screening)
async def analyze(
    media: Annotated[UploadFile, File()], context: Annotated[str, Form()]
):
    try:
        ctype = (media.content_type or "").lower()
        fname = (media.filename or "").lower()
        if ctype in ALLOWED_IMAGE_MIMES:
            pass_mime: str | None = ctype
        elif ctype in ("", "application/octet-stream") and fname.endswith(ALLOWED_IMAGE_EXTS):
            pass_mime = None  # Validate via Pillow magic bytes inside read_image()
        else:
            raise ScreeningError("format", "রঙিন JPEG, PNG, WebP বা HEIC ছবি দিন।", 415)
        if len(context) > 16384:
            raise ScreeningError("context", "রোগীর তথ্য যাচাই করুন।")
        data = Context.model_validate_json(context)
        answers = data.answers
        image = await media.read(MAX_BYTES + 1)
        return await run_in_threadpool(
            analyze_anemia,
            image,
            answers.regular_iron_tablets,
            answers.long_term_paleness,
            answers.family_transfusion_history,
            data.patient.weeks,
            mime=pass_mime,
            debug_overlay=data.debug_overlay,
        )
    except ValidationError as exc:
        raise HTTPException(
            422,
            {"code": "context", "message": "গর্ভকাল (০–৪২ সপ্তাহ) ও তিনটি উত্তর যাচাই করুন।"},
        ) from exc
    except ScreeningError as exc:
        raise HTTPException(
            exc.status, {"code": exc.code, "message": str(exc)}
        ) from exc
    finally:
        await media.close()
