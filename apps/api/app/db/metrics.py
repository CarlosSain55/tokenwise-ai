"""Record and aggregate anonymous run metrics.

Recording is best-effort: a database problem must never fail an analysis request.
Only aggregates are exposed; individual rows are never returned by the API.
"""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AnalysisRun

logger = logging.getLogger(__name__)


def record_run(
    db: Session,
    *,
    feature: str,
    model: str,
    strategy: str,
    original_tokens: int,
    optimized_tokens: int,
    reduction_percentage: float,
) -> None:
    try:
        db.add(
            AnalysisRun(
                feature=feature,
                model=model,
                strategy=strategy,
                original_tokens=original_tokens,
                optimized_tokens=optimized_tokens,
                saved_tokens=original_tokens - optimized_tokens,
                reduction_percentage=reduction_percentage,
            )
        )
        db.commit()
    except Exception:  # pragma: no cover - logged, never raised to the client
        db.rollback()
        logger.exception("Could not record run metrics")


def aggregate_stats(db: Session) -> dict:
    """Totals overall, per feature and per model."""
    totals = db.execute(
        select(
            func.count(AnalysisRun.id),
            func.coalesce(func.sum(AnalysisRun.original_tokens), 0),
            func.coalesce(func.sum(AnalysisRun.saved_tokens), 0),
            func.coalesce(func.avg(AnalysisRun.reduction_percentage), 0.0),
        )
    ).one()

    def grouped(column) -> list[dict]:
        rows = db.execute(
            select(
                column,
                func.count(AnalysisRun.id),
                func.coalesce(func.sum(AnalysisRun.saved_tokens), 0),
            )
            .group_by(column)
            .order_by(func.count(AnalysisRun.id).desc())
        ).all()
        return [
            {"name": name, "runs": runs, "saved_tokens": int(saved)} for name, runs, saved in rows
        ]

    return {
        "total_runs": int(totals[0]),
        "total_input_tokens": int(totals[1]),
        "total_saved_tokens": int(totals[2]),
        "average_reduction_percentage": round(float(totals[3]), 2),
        "by_feature": grouped(AnalysisRun.feature),
        "by_model": grouped(AnalysisRun.model),
    }
