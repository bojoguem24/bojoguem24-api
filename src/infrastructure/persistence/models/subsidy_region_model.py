"""Many-to-many association table between subsidies and regions.

Declared as a bare SQLAlchemy Table (not a mapped class) so it can be
passed directly to the ``secondary`` parameter of SubsidyModel.regions.
"""
from sqlalchemy import Column, ForeignKey, String, Table

from src.infrastructure.persistence.database import Base

subsidy_region_table = Table(
    "subsidy_regions",
    Base.metadata,
    Column(
        "subsidy_id",
        String(64),
        ForeignKey("subsidies.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "region_id",
        String(36),
        ForeignKey("regions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
