"""Add worker_id and claimed_at to research_tasks for durable task claiming.

Revision ID: 0003_task_claims
Revises: 0002_report_version
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_task_claims"
down_revision: str | Sequence[str] | None = "0002_report_version"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "research_tasks",
        sa.Column("worker_id", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "research_tasks",
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("research_tasks", "claimed_at")
    op.drop_column("research_tasks", "worker_id")
