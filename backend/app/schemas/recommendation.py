from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FoodRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    listing_id: int
    food_name: str
    description: str | None
    category: str
    image_url: str | None
    restaurant_id: int
    restaurant_name: str
    campus_location: str
    regular_price: Decimal = Field(ge=0)
    discounted_price: Decimal = Field(ge=0)
    discount_percentage: float = Field(ge=0, le=100)
    available_quantity: int = Field(gt=0)
    pickup_date: date
    pickup_start_time: time
    pickup_end_time: time
    recommendation_score: float = Field(ge=0, le=100)
    component_scores: dict[str, float]
    recommendation_reasons: list[str]


class StudentRecommendationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy: Literal["personalized", "cold_start"]
    total_eligible: int = Field(ge=0)
    total_ranked: int = Field(ge=0)
    limit: int = Field(ge=1, le=50)
    offset: int = Field(ge=0)
    returned: int = Field(ge=0)
    candidate_limit: int = Field(gt=0)
    candidate_count: int = Field(ge=0)
    sufficient_booking_history: bool
    ranking_method: Literal["tfidf_cosine", "category_frequency", "none"]
    recommendation_timestamp: datetime
    recommendations: list[FoodRecommendation]
