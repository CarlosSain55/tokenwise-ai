"""REST endpoint for HACO context selection. Queries and context are never stored."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import get_optional_user
from app.core.config import settings
from app.db.metrics import record_run
from app.db.session import get_db
from app.features.context.schemas import ContextSelectionRequest, ContextSelectionResponse
from app.features.context.service import MandatoryBudgetInsufficient, select_context
from app.features.validation import ensure_model_access

router = APIRouter(prefix="/context", tags=["context"])


@router.post("/select", response_model=ContextSelectionResponse)
def select(
    request: ContextSelectionRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[object, Depends(get_optional_user)],
) -> ContextSelectionResponse:
    """Rank and select context within a token budget."""
    ensure_model_access(request.model, user)
    try:
        result = select_context(request)
    except MandatoryBudgetInsufficient as error:
        raise HTTPException(status_code=409, detail=error.to_detail()) from error
    except ValueError as error:  # e.g. hybrid ranking requested but unavailable
        raise HTTPException(status_code=422, detail=str(error)) from error

    if settings.record_metrics:
        record_run(
            db,
            feature="context",
            model=result.model,
            strategy=f"context_{result.ranking_method}",
            original_tokens=result.original_prompt_tokens,
            optimized_tokens=result.optimized_prompt_tokens,
            reduction_percentage=result.prompt_reduction_percentage,
        )
    return result
