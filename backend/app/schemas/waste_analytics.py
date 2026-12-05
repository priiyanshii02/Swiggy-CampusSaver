from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalyticsPeriod(BaseModel):
    start_date: date
    end_date: date
    timezone: str = "Asia/Kolkata"
    group_by: Literal["daily", "weekly", "monthly"] | None = None


class WasteAnalyticsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["platform", "restaurant"]
    restaurant_id: int | None = None
    restaurant_name: str | None = None
    generated_at: datetime
    period: AnalyticsPeriod
    metrics: dict[str, Any]
    data_quality: dict[str, Any]
    trends: list[dict[str, Any]] = Field(default_factory=list)
    restaurant_breakdown: list[dict[str, Any]] = Field(default_factory=list)
    category_breakdown: list[dict[str, Any]] = Field(default_factory=list)


class WasteTrendsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    generated_at: datetime
    period: AnalyticsPeriod
    timezone: str = "Asia/Kolkata"
    restaurant_id: int | None = None
    cohort_note: str
    data_quality: dict[str, Any]
    trends: list[dict[str, Any]] = Field(default_factory=list)
