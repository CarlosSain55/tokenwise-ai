"""User accounts and per-user history."""

from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import User, UserRun

MAX_HISTORY_PER_USER = 500


def upsert_user(db: Session, identity) -> User:
    """Return the user for a verified identity, creating it on first sign-in."""
    user = db.scalar(select(User).where(User.subject == identity.subject))
    now = datetime.now(UTC)
    if user is None:
        user = User(subject=identity.subject, email=identity.email, name=identity.name)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:  # two first requests raced; use the winner
            db.rollback()
            user = db.scalar(select(User).where(User.subject == identity.subject))
            if user is None:
                raise
        db.refresh(user)
        return user

    changed = False
    for field in ("email", "name"):
        value = getattr(identity, field)
        if value and getattr(user, field) != value:
            setattr(user, field, value)
            changed = True
    last_seen = user.last_seen_at
    if last_seen.tzinfo is None:  # SQLite returns naive datetimes
        last_seen = last_seen.replace(tzinfo=UTC)
    if changed or (now - last_seen).total_seconds() > 300:
        user.last_seen_at = now
        db.commit()
    return user


def add_runs(db: Session, user: User, runs: list[dict]) -> list[UserRun]:
    rows = [UserRun(user_id=user.id, **run) for run in runs]
    db.add_all(rows)
    db.commit()
    _trim(db, user)
    for row in rows:
        db.refresh(row)
    return rows


def _trim(db: Session, user: User) -> None:
    """Keep only the newest MAX_HISTORY_PER_USER runs."""
    count = db.scalar(select(func.count(UserRun.id)).where(UserRun.user_id == user.id)) or 0
    if count <= MAX_HISTORY_PER_USER:
        return
    cutoff_ids = db.scalars(
        select(UserRun.id)
        .where(UserRun.user_id == user.id)
        .order_by(UserRun.created_at.desc(), UserRun.id.desc())
        .offset(MAX_HISTORY_PER_USER)
    ).all()
    db.execute(delete(UserRun).where(UserRun.id.in_(cutoff_ids)))
    db.commit()


def list_runs(db: Session, user: User, limit: int) -> list[UserRun]:
    return list(
        db.scalars(
            select(UserRun)
            .where(UserRun.user_id == user.id)
            .order_by(UserRun.created_at.desc(), UserRun.id.desc())
            .limit(limit)
        )
    )


def delete_run(db: Session, user: User, run_id: int) -> bool:
    result = db.execute(delete(UserRun).where(UserRun.user_id == user.id, UserRun.id == run_id))
    db.commit()
    return result.rowcount > 0


def clear_runs(db: Session, user: User) -> int:
    result = db.execute(delete(UserRun).where(UserRun.user_id == user.id))
    db.commit()
    return result.rowcount
