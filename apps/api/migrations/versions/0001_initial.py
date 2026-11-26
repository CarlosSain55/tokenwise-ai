"""Initial schema: anonymous metrics, users, per-user history.

Tables that already exist (databases created before migrations were introduced)
are skipped, so existing local databases upgrade cleanly.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _exists(name: str) -> bool:
    return name in sa.inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    if not _exists("analysis_runs"):
        op.create_table(
            "analysis_runs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("feature", sa.String(20), nullable=False),
            sa.Column("model", sa.String(80), nullable=False),
            sa.Column("strategy", sa.String(80), nullable=False),
            sa.Column("original_tokens", sa.Integer(), nullable=False),
            sa.Column("optimized_tokens", sa.Integer(), nullable=False),
            sa.Column("saved_tokens", sa.Integer(), nullable=False),
            sa.Column("reduction_percentage", sa.Float(), nullable=False),
        )
        op.create_index("ix_analysis_runs_created_at", "analysis_runs", ["created_at"])
        op.create_index("ix_analysis_runs_feature", "analysis_runs", ["feature"])

    if not _exists("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("subject", sa.String(200), nullable=False),
            sa.Column("email", sa.String(200), nullable=True),
            sa.Column("name", sa.String(200), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_subject", "users", ["subject"], unique=True)

    if not _exists("user_runs"):
        op.create_table(
            "user_runs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("model", sa.String(80), nullable=False),
            sa.Column("level", sa.String(20), nullable=True),
            sa.Column("original_tokens", sa.Integer(), nullable=False),
            sa.Column("optimized_tokens", sa.Integer(), nullable=False),
            sa.Column("saved_tokens", sa.Integer(), nullable=False),
            sa.Column("reduction_percentage", sa.Float(), nullable=False),
            sa.Column("original_text", sa.Text(), nullable=True),
            sa.Column("optimized_text", sa.Text(), nullable=True),
        )
        op.create_index("ix_user_runs_user_id", "user_runs", ["user_id"])
        op.create_index("ix_user_runs_created_at", "user_runs", ["created_at"])


def downgrade() -> None:
    op.drop_table("user_runs")
    op.drop_table("users")
    op.drop_table("analysis_runs")
