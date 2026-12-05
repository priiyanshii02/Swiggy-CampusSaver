from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SurplusModelInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_version: str
    model_type: Literal["historical_mean", "random_forest"]
    training_timestamp: datetime
    dataset_source: Literal["actual", "synthetic"]
    demonstration_only: bool
    training_date_range: dict[str, str]
    testing_date_range: dict[str, str]
    training_sample_count: int
    testing_sample_count: int
    feature_names: list[str]
    comparison_metrics: dict[str, dict[str, float | int | None]]
    selected_metrics: dict[str, float | int | None]
    evaluation_scope: str
    target_semantics: str
    hyperparameters: dict[str, object] | None = None
    refit_date_range: dict[str, str] | None = None
    refit_sample_count: int | None = None
    validation_date_range: dict[str, str] | None = None
    validation_metrics: dict[str, dict[str, float | int | None]] | None = None
    validation_sample_count: int | None = None
    evaluation_protocol: str | None = None
    artifact_sha256: str | None = None


class SurplusForecastDay(BaseModel):
    date: date
    predicted_surplus_quantity: float = Field(ge=0)


class SurplusForecastResponse(BaseModel):
    restaurant_id: int
    start_date: date
    horizon: int = Field(ge=1, le=30)
    dataset_source: Literal["actual", "synthetic"]
    demonstration_only: bool
    advisory_note: str
    model: SurplusModelInfo
    forecasts: list[SurplusForecastDay]
