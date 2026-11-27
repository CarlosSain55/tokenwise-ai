"""Aggregate, anonymous usage statistics (no individual runs, no text)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import require_admin
from app.core.config import settings
from app.db.metrics import aggregate_stats
from app.db.session import get_db

router = APIRouter(tags=["stats"])


class GroupStat(BaseModel):
    name: str
    runs: int
    saved_tokens: int


class StatsOut(BaseModel):
    recording_enabled: bool
    total_runs: int
    total_input_tokens: int
    total_saved_tokens: int
    average_reduction_percentage: float
    by_feature: list[GroupStat]
    by_model: list[GroupStat]


@router.get("/stats", response_model=StatsOut, dependencies=[Depends(require_admin)])
def stats(db: Annotated[Session, Depends(get_db)]) -> StatsOut:
    """Server-wide totals. Admins only (ADMIN_EMAILS)."""
    return StatsOut(recording_enabled=settings.record_metrics, **aggregate_stats(db))
