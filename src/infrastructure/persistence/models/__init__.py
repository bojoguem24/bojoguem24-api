"""ORM model registry — import all models so Alembic autogenerate detects them."""
from src.infrastructure.persistence.models.category_model import CategoryModel
from src.infrastructure.persistence.models.ministry_model import MinistryModel
from src.infrastructure.persistence.models.region_model import RegionModel
from src.infrastructure.persistence.models.subsidy_model import SubsidyModel
from src.infrastructure.persistence.models.subsidy_region_model import subsidy_region_table
from src.infrastructure.persistence.models.sync_log_model import SyncLogModel

__all__ = [
    "CategoryModel",
    "MinistryModel",
    "RegionModel",
    "SubsidyModel",
    "SyncLogModel",
    "subsidy_region_table",
]
