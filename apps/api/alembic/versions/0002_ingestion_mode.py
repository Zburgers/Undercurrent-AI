"""Persist the selected ingestion compliance mode.

Revision ID: 0002_ingestion_mode
Revises: 0001_initial
Create Date: 2026-07-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_ingestion_mode"
down_revision: str | None = "0001_initial"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ingestion_jobs",
        sa.Column(
            "ingestion_mode",
            sa.String(length=32),
            nullable=False,
            server_default="local_research",
        ),
    )


def downgrade() -> None:
    op.drop_column("ingestion_jobs", "ingestion_mode")
