from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AdminAnalyticsBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    generated_at: datetime


class AdminOverviewResponse(AdminAnalyticsBase):
    period: dict[str, Any]
    current_platform_totals: dict[str, Any]
    date_filtered_activity: dict[str, Any]
    financial_analytics: dict[str, Any]
    food_rescue_analytics: dict[str, Any]
    food_rescue_data_quality: dict[str, Any]
    operational_indicators: dict[str, Any]
    ai_model_status_summary: list[dict[str, Any]]
    metric_definitions: dict[str, str]
    data_quality: dict[str, Any]


class AdminTrendsResponse(AdminAnalyticsBase):
    period: dict[str, Any]
    restaurant_id_filter: int | None = None
    data_quality: dict[str, Any]
    metric_time_bases: dict[str, str]
    trends: list[dict[str, Any]] = Field(default_factory=list)


class AdminRestaurantBreakdownResponse(AdminAnalyticsBase):
    period: dict[str, Any]
    pagination: dict[str, int]
    restaurant_activity_basis: str
    items: list[dict[str, Any]] = Field(default_factory=list)


class AdminEventsAnalyticsResponse(AdminAnalyticsBase):
    period: dict[str, Any]
    restaurant_id_filter_applies_to: str
    events: dict[str, Any]
    quotation_requests: dict[str, Any]
    quotations: dict[str, Any]
    event_orders: dict[str, Any]
    financial_summary: dict[str, Any]
    data_quality: dict[str, Any]


class AdminModelsResponse(AdminAnalyticsBase):
    artifact_policy: str
    training_performed: bool
    models: list[dict[str, Any]]
