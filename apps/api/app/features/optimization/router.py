"""HTTP routes for prompt analysis. Prompt text is never stored."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.metrics import record_run
from app.db.session import get_db
from app.features.optimization.schemas import OptimizationRequest, OptimizationResponse
from app.features.optimization.service import analyze_prompt

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.post("/analyze", response_model=OptimizationResponse)
def optimize(
    request: OptimizationRequest, db: Annotated[Session, Depends(get_db)]
) -> OptimizationResponse:
    """Compress a prompt and measure the token savings."""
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
