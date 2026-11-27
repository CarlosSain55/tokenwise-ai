"""The signed-in user's account and history."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.auth import require_user
from app.core.config import settings
from app.db.models import User
from app.db.session import get_db
from app.db.users import MAX_HISTORY_PER_USER, add_runs, clear_runs, delete_run, list_runs

router = APIRouter(prefix="/me", tags=["account"])

MAX_TEXT_CHARS = 100_000


class MeOut(BaseModel):
    id: int
    email: str | None
    name: str | None
    created_at: datetime
    is_admin: bool = False


class RunIn(BaseModel):
    model: str = Field(max_length=80)
    level: str | None = Field(default=None, max_length=20)
    original_tokens: int = Field(ge=0)
    optimized_tokens: int = Field(ge=0)
    saved_tokens: int
    reduction_percentage: float = Field(ge=-100, le=100)
    # Only sent when the user opted in for this run.
    original_text: str | None = Field(default=None, max_length=MAX_TEXT_CHARS)
    optimized_text: str | None = Field(default=None, max_length=MAX_TEXT_CHARS)
    # Allows importing runs from browser history with their original time.
    created_at: datetime | None = None

    @field_validator("created_at")
    @classmethod
    def not_in_future(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return min(value, datetime.now(UTC))


class RunsIn(BaseModel):
    runs: list[RunIn] = Field(min_length=1, max_length=50)


class RunOut(BaseModel):
    id: int
    created_at: datetime
    model: str
    level: str | None
    original_tokens: int
    optimized_tokens: int
    saved_tokens: int
    reduction_percentage: float
    original_text: str | None
    optimized_text: str | None

    model_config = {"from_attributes": True}


@router.get("", response_model=MeOut)
def me(user: Annotated[User, Depends(require_user)]) -> MeOut:
    return MeOut(
        id=user.id,
        email=user.email,
        name=user.name,
        created_at=user.created_at,
        is_admin=settings.is_admin_email(user.email),
    )


@router.get("/history", response_model=list[RunOut])
def history(
    user: Annotated[User, Depends(require_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=100, ge=1, le=MAX_HISTORY_PER_USER),
):
    return list_runs(db, user, limit)


@router.post("/history", response_model=list[RunOut], status_code=201)
def save_history(
    body: RunsIn,
    user: Annotated[User, Depends(require_user)],
    db: Annotated[Session, Depends(get_db)],
):
    runs = []
    for run in body.runs:
        data = run.model_dump()
        if data["created_at"] is None:
            del data["created_at"]
        runs.append(data)
    return add_runs(db, user, runs)


@router.delete("/history/{run_id}", status_code=204)
def remove_run(
    run_id: int,
    user: Annotated[User, Depends(require_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    if not delete_run(db, user, run_id):
        raise HTTPException(status_code=404, detail="Run not found")
    return Response(status_code=204)


@router.delete("/history", status_code=204)
def remove_all(
    user: Annotated[User, Depends(require_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    clear_runs(db, user)
    return Response(status_code=204)
