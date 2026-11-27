"""Health checks: liveness (/health) and readiness including the database (/health/ready)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(tags=["health"])
logger = logging.getLogger("tokenwise.health")


@router.get("/health")
def health() -> dict[str, str]:
    """The process is up (cheap; for uptime monitors)."""
    return {"status": "ok", "service": "tokenwise-api"}


@router.get("/health/ready")
def ready(db: Annotated[Session, Depends(get_db)]):
    """The API can serve requests: the database answers. 503 otherwise."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Readiness check failed")
        return JSONResponse(
            status_code=503, content={"status": "unavailable", "database": "unreachable"}
        )
    return {"status": "ok", "database": "ok"}
