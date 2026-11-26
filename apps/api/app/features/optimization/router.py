"""HTTP routes for prompt analysis. Prompt text is never stored."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import get_optional_user
from app.core.config import settings
from app.db.metrics import record_run
from app.db.session import get_db
from app.features.optimization.schemas import OptimizationRequest, OptimizationResponse
from app.features.optimization.service import analyze_prompt
from app.features.validation import ensure_model_access

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.post("/analyze", response_model=OptimizationResponse)
def optimize(
    request: OptimizationRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[object, Depends(get_optional_user)],
) -> OptimizationResponse:
    """Compress a prompt and measure the token savings."""
    ensure_model_access(request.model, user)
    result = analyze_prompt(request)
    if settings.record_metrics:
        record_run(
            db,
            feature="optimizer",
            model=result.model,
            strategy=result.strategy,
            original_tokens=result.original_tokens,
            optimized_tokens=result.optimized_tokens,
            reduction_percentage=result.reduction_percentage,
        )
    return result
