from pydantic import BaseModel


class StatsResponse(BaseModel):
    total_subsidies: int
    active_subsidies: int
    inactive_subsidies: int
    draft_subsidies: int
    total_categories: int
