from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from ..anemia.engine import analyze_anemia
from ..anemia.image_quality import ScreeningError
from ..config import MAX_BYTES
from ..schemas import Context, Screening

router = APIRouter()


@router.get("/api/anemia/health")
def health():
    return {"status": "ok"}


@router.post("/api/anemia/analyze", response_model=Screening)
async def analyze(
    media: Annotated[UploadFile, File()], context: Annotated[str, Form()]
):
    try:
        if media.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise ScreeningError("format", "রঙিন JPEG, PNG বা WebP ছবি দিন।", 415)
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
            mime=media.content_type,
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
