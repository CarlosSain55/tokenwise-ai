"""Database tables.

- ``analysis_runs``: anonymous token counts for /stats. Never contains text.
- ``users``: one row per Google/GitHub account that signed in.
- ``user_runs``: a signed-in user's own history. Prompt text only with per-run opt-in.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(UTC)


class AnalysisRun(Base):
    """One optimizer request: token counts only."""

    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    feature: Mapped[str] = mapped_column(
        String(20), index=True
    )  # "optimizer" ("context" in older rows)
    model: Mapped[str] = mapped_column(String(80))
    strategy: Mapped[str] = mapped_column(String(80))
    original_tokens: Mapped[int] = mapped_column(Integer)
    optimized_tokens: Mapped[int] = mapped_column(Integer)
    saved_tokens: Mapped[int] = mapped_column(Integer)
    reduction_percentage: Mapped[float] = mapped_column(Float)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UserRun(Base):
    __tablename__ = "user_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    model: Mapped[str] = mapped_column(String(80))
    level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    original_tokens: Mapped[int] = mapped_column(Integer)
    optimized_tokens: Mapped[int] = mapped_column(Integer)
    saved_tokens: Mapped[int] = mapped_column(Integer)
    reduction_percentage: Mapped[float] = mapped_column(Float)
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    optimized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
