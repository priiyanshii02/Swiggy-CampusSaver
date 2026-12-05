from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ForecastAvailability(BaseModel):
    available: bool
    source: Literal["actual", "synthetic"] | None = None
    reason: str
    demand_quantity: float | None = None
    surplus_quantity: float | None = None


class PricingRecommendationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    listing_id: int
    restaurant_id: int
    available: bool
    unavailable_reason: str | None = None
    pickup_date: date | None
    regular_price: Decimal = Field(ge=0)
    current_discounted_price: Decimal = Field(ge=0)
    recommended_discounted_price: Decimal = Field(ge=0)
    current_discount_percentage: float = Field(ge=0, le=100)
    recommended_discount_percentage: float = Field(ge=0, le=100)
    additional_savings: Decimal = Field(ge=0)
    available_quantity: int = Field(ge=0)
    minutes_until_pickup_closes: float | None = None
    time_based_adjustment_percent: float = Field(ge=0)
    inventory_based_adjustment_percent: float = Field(ge=0)
    forecast_based_adjustment_percent: float = Field(ge=0)
    pricing_strategy: Literal["rule_based", "hybrid"]
    applied_constraints: list[str]
    forecast_availability: ForecastAvailability
    reasons: list[str]
    recommendation_timestamp: datetime
    advisory_only: bool
