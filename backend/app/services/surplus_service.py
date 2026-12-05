"""Advisory forecasts of restaurant listed surplus supply."""
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

import pandas as pd
from sqlalchemy.orm import Session

from app.ml.data_loader import extract_ml_data
from app.ml.model_registry import ModelUnavailableError, load_surplus_artifact
from app.ml.preprocessing import LOCAL_TZ
from app.ml.surplus_prediction import (FEATURE_NAMES, MIN_HISTORY, HistoricalMeanSurplus,
    InsufficientSurplusHistory, feature_row, normalize_daily_dataset, prepare_restaurant_surplus_dataset)

DatasetSource = Literal["actual", "synthetic"]
SYNTHETIC_DATASET = Path(__file__).resolve().parents[2] / "datasets" / "synthetic" / "synthetic_surplus.csv"


def _synthetic_history():
    if not SYNTHETIC_DATASET.is_file():
        raise InsufficientSurplusHistory("Synthetic surplus history is missing; generate it explicitly first")
    frame = pd.read_csv(SYNTHETIC_DATASET)
    if "synthetic" not in frame or "restaurant_id" not in frame or not frame.synthetic.fillna(False).astype(bool).all():
        raise InsufficientSurplusHistory("Synthetic surplus history is not labelled or has an incompatible format")
    return normalize_daily_dataset(frame)


def _history(source, restaurant_id, start_date, db):
    daily = prepare_restaurant_surplus_dataset(extract_ml_data(db)) if source == "actual" else _synthetic_history()
    if daily.empty:
        return daily
    return daily[(daily.restaurant_id == restaurant_id) & (daily.local_date < start_date)].sort_values("local_date").reset_index(drop=True)


def get_surplus_model_info(source):
    return load_surplus_artifact(source)[1]


def forecast_surplus(*, restaurant_id: int, start_date: date, horizon: int, source: DatasetSource, db: Session):
    if horizon < 1 or horizon > 30:
        raise ValueError("horizon must be between 1 and 30 days")
    if start_date < datetime.now(LOCAL_TZ).date():
        raise ValueError("start_date must be today or a future date")
    model, metadata = load_surplus_artifact(source)
    history_frame = _history(source, restaurant_id, start_date, db)
    if history_frame.empty:
        raise InsufficientSurplusHistory(f"No {source} surplus history exists for restaurant {restaurant_id} before {start_date}")
    history = dict(zip(history_frame.local_date, history_frame.initial_surplus_quantity.astype(float)))
    forecasts = []
    for offset in range(horizon):
        day = start_date + timedelta(days=offset)
        features = feature_row(restaurant_id, day, history)
        if isinstance(model, HistoricalMeanSurplus):
            value = model.predict_one(restaurant_id, features)
        else:
            value = float(model.predict(pd.DataFrame([features], columns=FEATURE_NAMES))[0])
        value = round(max(0.0, float(value)), 2)
        forecasts.append({"date": day, "predicted_surplus_quantity": value})
        history[day] = value
    return {"restaurant_id": restaurant_id, "start_date": start_date, "horizon": horizon,
            "dataset_source": source, "demonstration_only": source == "synthetic", "model": metadata,
            "advisory_note": "Estimate of listed initial-stock supply only; not total food waste or unlisted surplus. Does not change inventory or create listings.",
            "forecasts": forecasts}
