from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EventMatchQuotation(BaseModel):
    quotation_id: int
    status: Literal["submitted", "under_review"]
    quoted_amount: Decimal = Field(ge=0)
    quantity_offered: int | None
    pricing_unit: Literal["per_person", "per_item"] | None
    valid_until: datetime | None
    scope_compatible: bool
    budget_comparable: bool
    budget_status: Literal["within_budget", "over_budget", "unknown"]
    scope_note: str
    currency_assumption: str


class HistoricalPerformanceEvidence(BaseModel):
    completed_order_count: int = Field(ge=0)
    minimum_sample_count: int
    score: float | None = Field(default=None, ge=0, le=1)
    interpretation: str


class EventRestaurantMatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    restaurant_id: int
    restaurant_name: str
    description: str | None
    campus_location: str | None
    matching_score: float | None = Field(default=None, ge=0, le=100)
    evidence_coverage: float = Field(ge=0, le=1)
    evidence_adjusted_rank: float | None = Field(default=None, ge=0, le=100)
    component_scores: dict[str, float]
    ranking_strategy: Literal["evidence_weighted", "unscored"]
    food_similarity_method: Literal["tfidf_cosine", "keyword_jaccard", "unknown"]
    food_safety_or_dietary_capability_verified: bool
    budget_compatibility_status: Literal["within_budget", "over_budget", "unknown"]
    selected_budget_quote_id: int | None
    current_event_quotations: list[EventMatchQuotation]
    capacity_evidence_status: Literal["current_event_offer", "historical_demonstration", "unknown"]
    capacity_evidence_quantity: int | None
    capacity_evidence_unit: Literal["per_person", "per_item"] | None
    capacity_evidence_note: str
    historical_performance: HistoricalPerformanceEvidence
    matching_reasons: list[str]
    missing_evidence: list[str]
    advisory_only: bool


class EventRestaurantMatchesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: int
    event_name: str
    event_date: date
    event_status: str
    event_budget: Decimal | None
    expected_attendees: int
    budget_per_attendee: Decimal | None
    campus_location: str
    total_eligible_candidates: int = Field(ge=0)
    total_ranked_candidates: int = Field(ge=0)
    limit: int = Field(ge=1, le=50)
    offset: int = Field(ge=0)
    returned: int = Field(ge=0)
    candidate_limit: int = Field(gt=0)
    candidate_count: int = Field(ge=0)
    matching_timestamp: datetime
    advisory_information: str
    matching_policy: str
    matches: list[EventRestaurantMatch]
