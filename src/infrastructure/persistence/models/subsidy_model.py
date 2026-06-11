"""SQLAlchemy ORM model for the subsidies table (3NF normalised)."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.persistence.database import Base
from src.infrastructure.persistence.models.subsidy_region_model import subsidy_region_table

if TYPE_CHECKING:
    from src.infrastructure.persistence.models.ministry_model import MinistryModel
    from src.infrastructure.persistence.models.region_model import RegionModel


class SubsidyModel(Base):
    """Row representation of a government subsidy programme.

    ``ministry_id`` is a nullable FK to the ministries table — resolved during
    sync.  ``ministry_obj`` uses lazy="joined" so a single query always fetches
    the ministry name without a second round-trip.

    Structured eligibility columns (income_level, family_status,
    employment_status, min_age, max_age) are populated by the sync pipeline and
    enable fast DB-level filtering.
    """

    __tablename__ = "subsidies"

    # ── identity ──────────────────────────────────────────────────────────────
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True, index=True)
    slug: Mapped[str | None] = mapped_column(String(256), nullable=True, unique=True, index=True)

    # ── core content ─────────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ministry_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("ministries.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    target_audience: Mapped[str] = mapped_column(Text, nullable=False, default="")
    eligibility_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="")
    benefit_amount: Mapped[str] = mapped_column(Text, nullable=False, default="")
    application_method: Mapped[str] = mapped_column(Text, nullable=False, default="")
    application_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")

    # ── lifecycle ─────────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # ── date window ───────────────────────────────────────────────────────────
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)

    # ── structured eligibility ────────────────────────────────────────────────
    min_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    income_level: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    family_status: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    employment_status: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    # ── raw payload ───────────────────────────────────────────────────────────
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # ── timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    # ── relationships ─────────────────────────────────────────────────────────
    ministry_obj: Mapped[MinistryModel | None] = relationship(
        "MinistryModel",
        back_populates="subsidies",
        lazy="joined",
        foreign_keys=[ministry_id],
    )
    regions: Mapped[list[RegionModel]] = relationship(
        "RegionModel",
        secondary=subsidy_region_table,
        lazy="noload",
    )
