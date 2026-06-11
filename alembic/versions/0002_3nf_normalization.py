"""3NF normalization: ministries, regions, sync_logs; refactor subsidies

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-11 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── ministries ────────────────────────────────────────────────────────────
    op.create_table(
        "ministries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("code", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_ministries_name", "ministries", ["name"], unique=True)
    op.create_index("ix_ministries_code", "ministries", ["code"], unique=True)

    # ── regions (self-referential) ────────────────────────────────────────────
    op.create_table(
        "regions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("code", sa.String(16), nullable=True),
        sa.Column("parent_id", sa.String(36), sa.ForeignKey("regions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_regions_name", "regions", ["name"])
    op.create_index("ix_regions_code", "regions", ["code"], unique=True)
    op.create_index("ix_regions_parent_id", "regions", ["parent_id"])

    # ── sync_logs ─────────────────────────────────────────────────────────────
    op.create_table(
        "sync_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="running"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_created", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_sync_logs_status", "sync_logs", ["status"])

    # ── alter subsidies: drop old column, add 3NF columns ────────────────────
    op.drop_index("ix_subsidies_ministry", table_name="subsidies")
    op.drop_column("subsidies", "ministry")

    op.add_column("subsidies", sa.Column("external_id", sa.String(128), nullable=True))
    op.add_column("subsidies", sa.Column("slug", sa.String(256), nullable=True))
    op.add_column(
        "subsidies",
        sa.Column(
            "ministry_id",
            sa.String(36),
            sa.ForeignKey("ministries.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("subsidies", sa.Column("application_url", sa.String(512), nullable=True))
    op.add_column("subsidies", sa.Column("min_age", sa.Integer(), nullable=True))
    op.add_column("subsidies", sa.Column("max_age", sa.Integer(), nullable=True))
    op.add_column("subsidies", sa.Column("income_level", sa.String(32), nullable=True))
    op.add_column("subsidies", sa.Column("family_status", sa.String(32), nullable=True))
    op.add_column("subsidies", sa.Column("employment_status", sa.String(32), nullable=True))
    op.add_column("subsidies", sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("subsidies", sa.Column("view_count", sa.Integer(), nullable=False, server_default="0"))

    op.create_index("ix_subsidies_external_id", "subsidies", ["external_id"], unique=True)
    op.create_index("ix_subsidies_slug", "subsidies", ["slug"], unique=True)
    op.create_index("ix_subsidies_ministry_id", "subsidies", ["ministry_id"])
    op.create_index("ix_subsidies_income_level", "subsidies", ["income_level"])
    op.create_index("ix_subsidies_family_status", "subsidies", ["family_status"])
    op.create_index("ix_subsidies_employment_status", "subsidies", ["employment_status"])
    op.create_index("ix_subsidies_is_deleted", "subsidies", ["is_deleted"])

    # GIN trgm index for Korean full-text similarity search on name + description
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX ix_subsidies_name_trgm ON subsidies USING gin (name gin_trgm_ops)"
    )

    # ── subsidy_regions (M2M junction) ────────────────────────────────────────
    op.create_table(
        "subsidy_regions",
        sa.Column(
            "subsidy_id",
            sa.String(64),
            sa.ForeignKey("subsidies.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "region_id",
            sa.String(36),
            sa.ForeignKey("regions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("subsidy_regions")

    op.execute("DROP INDEX IF EXISTS ix_subsidies_name_trgm")
    op.drop_index("ix_subsidies_is_deleted", table_name="subsidies")
    op.drop_index("ix_subsidies_employment_status", table_name="subsidies")
    op.drop_index("ix_subsidies_family_status", table_name="subsidies")
    op.drop_index("ix_subsidies_income_level", table_name="subsidies")
    op.drop_index("ix_subsidies_ministry_id", table_name="subsidies")
    op.drop_index("ix_subsidies_slug", table_name="subsidies")
    op.drop_index("ix_subsidies_external_id", table_name="subsidies")

    op.drop_column("subsidies", "view_count")
    op.drop_column("subsidies", "is_deleted")
    op.drop_column("subsidies", "employment_status")
    op.drop_column("subsidies", "family_status")
    op.drop_column("subsidies", "income_level")
    op.drop_column("subsidies", "max_age")
    op.drop_column("subsidies", "min_age")
    op.drop_column("subsidies", "application_url")
    op.drop_column("subsidies", "ministry_id")
    op.drop_column("subsidies", "slug")
    op.drop_column("subsidies", "external_id")

    op.add_column("subsidies", sa.Column("ministry", sa.String(128), nullable=False, server_default=""))
    op.create_index("ix_subsidies_ministry", "subsidies", ["ministry"])

    op.drop_table("sync_logs")
    op.drop_table("regions")
    op.drop_table("ministries")
