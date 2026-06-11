"""SQLAlchemy ORM model for the ministries table."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.persistence.database import Base


class MinistryModel(Base):
    """Normalised ministry (부처) table.

    Populated lazily during sync via upsert_by_names().
    The ``code`` column holds the ISO/internal ministry code when available.
    """

    __tablename__ = "ministries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    code: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    subsidies: Mapped[list] = relationship("SubsidyModel", back_populates="ministry_obj", lazy="noload")
