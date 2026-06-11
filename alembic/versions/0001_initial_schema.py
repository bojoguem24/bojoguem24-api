"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-06-11 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── categories ─────────────────────────────────────────────────────────────
    op.create_table(
        "categories",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("slug", sa.String(128), nullable=False),
        sa.Column("parent_id", sa.String(64), nullable=True),
    )
    op.create_index("ix_categories_slug", "categories", ["slug"], unique=True)
    op.create_index("ix_categories_parent_id", "categories", ["parent_id"])

    # ── subsidies ──────────────────────────────────────────────────────────────
    op.create_table(
        "subsidies",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("ministry", sa.String(128), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("target_audience", sa.Text(), nullable=False),
        sa.Column("eligibility_criteria", sa.Text(), nullable=False),
        sa.Column("benefit_amount", sa.Text(), nullable=False),
        sa.Column("application_method", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="active",
        ),
        sa.Column("source_url", sa.String(512), nullable=False, server_default=""),
        sa.Column("raw_data", sa.JSON(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_subsidies_name", "subsidies", ["name"])
    op.create_index("ix_subsidies_ministry", "subsidies", ["ministry"])
    op.create_index("ix_subsidies_category", "subsidies", ["category"])
    op.create_index("ix_subsidies_status", "subsidies", ["status"])
    op.create_index("ix_subsidies_start_date", "subsidies", ["start_date"])
    op.create_index("ix_subsidies_end_date", "subsidies", ["end_date"])


def downgrade() -> None:
    op.drop_table("subsidies")
    op.drop_table("categories")
