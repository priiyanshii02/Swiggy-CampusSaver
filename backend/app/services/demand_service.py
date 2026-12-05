"""Advisory restaurant demand forecasts from explicitly selected artifacts."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import pandas as pd
from sqlalchemy.orm import Session

from app.ml.data_loader import extract_ml_data
from app.ml.demand_forecasting import (
    FEATURE_NAMES,
    MIN_HISTORY,
    HistoricalMeanForecaster,
    InsufficientDemandHistory,
    feature_row,
    normalize_daily_dataset,
    prepare_restaurant_demand_dataset,
)
from app.ml.model_registry import ModelUnavailableError, load_artifact
from app.ml.preprocessing import LOCAL_TZ

DatasetSource = Literal["actual", "synthetic"]
SYNTHETIC_DATASET = Path(__file__).resolve().parents[2] / "datasets" / "synthetic" / "synthetic_demand.csv"


def _load_synthetic_history() -> pd.DataFrame:
    if not SYNTHETIC_DATASET.is_file():
        raise InsufficientDemandHistory("Synthetic demonstration history is missing; generate it explicitly first")
    frame = pd.read_csv(SYNTHETIC_DATASET)
    if "synthetic" not in frame or "restaurant_id" not in frame or not frame["synthetic"].fillna(False).astype(bool).all():
        raise InsufficientDemandHistory("Synthetic history is not clearly labelled or has an incompatible format")
    return normalize_daily_dataset(frame)


def _history_for_source(
    source: DatasetSource,
    restaurant_id: int,
    start_date: date,
    db: Session,
) -> pd.DataFrame:
    if source == "actual":
        daily = prepare_restaurant_demand_dataset(extract_ml_data(db))
    else:
        daily = _load_synthetic_history()
    if daily.empty:
        return daily
    history = daily[(daily.restaurant_id.astype(int) == restaurant_id) & (daily.local_date < start_date)]
    return history.sort_values("local_date").reset_index(drop=True)


def get_model_info(source: DatasetSource) -> dict[str, Any]:
    _, metadata = load_artifact(source)
    return metadata


def forecast_demand(
    *,
    restaurant_id: int,
    start_date: date,
    horizon: int,
    source: DatasetSource,
    db: Session,
) -> dict[str, Any]:
    if horizon < 1 or horizon > 30:
        raise ValueError("horizon must be between 1 and 30 days")
    today = datetime.now(LOCAL_TZ).date()
    if start_date < today:
        raise ValueError("start_date must be today or a future date")
    model, metadata = load_artifact(source)
    history_frame = _history_for_source(source, restaurant_id, start_date, db)
    if history_frame.empty or history_frame.restaurant_id.nunique() == 0:
        raise InsufficientDemandHistory(f"No {source} demand history exists for restaurant {restaurant_id} before {start_date}")
    values = history_frame.daily_booked_quantity.astype(float).tolist()
    if len(values) < MIN_HISTORY:
        raise InsufficientDemandHistory(
            f"Restaurant {restaurant_id} has {len(values)} prior observed days; at least {MIN_HISTORY} are required"
        )
    forecasts = []
    for offset in range(horizon):
        forecast_date = start_date + timedelta(days=offset)
        features = feature_row(restaurant_id, forecast_date, values)
        if isinstance(model, HistoricalMeanForecaster):
            prediction = model.predict_one(restaurant_id, features)
        else:
            prediction = float(model.predict(pd.DataFrame([features], columns=FEATURE_NAMES))[0])
        prediction = round(max(0.0, float(prediction)), 2)
        forecasts.append({"date": forecast_date, "predicted_booked_quantity": prediction})
        # Recursive multi-day features consume only earlier predictions.
        values.append(prediction)
    return {
        "restaurant_id": restaurant_id,
        "start_date": start_date,
        "horizon": horizon,
        "dataset_source": source,
        "demonstration_only": source == "synthetic",
        "advisory_note": "Advisory estimate of observed booking quantities; not unconstrained customer demand.",
        "model": metadata,
        "forecasts": forecasts,
    }

