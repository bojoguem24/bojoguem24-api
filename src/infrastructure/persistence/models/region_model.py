"""SQLAlchemy ORM model for the regions table (self-referential hierarchy)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.persistence.database import Base


class RegionModel(Base):
    """Administrative region (지역) table with two-level hierarchy.

    Top-level rows (시도) have parent_id=NULL.
    Second-level rows (시군구) point to their 시도 via parent_id.
    ``code`` stores the B-code used in Korean address systems.
    """

    __tablename__ = "regions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    code: Mapped[str | None] = mapped_column(String(16), nullable=True, unique=True)
    parent_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("regions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    parent: Mapped[RegionModel | None] = relationship(
        "RegionModel", remote_side="RegionModel.id", lazy="noload"
    )
    children: Mapped[list[RegionModel]] = relationship(
        "RegionModel", back_populates="parent", lazy="noload"
    )
