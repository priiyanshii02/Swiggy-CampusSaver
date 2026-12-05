"""Restaurant level listed surplus preparation, training and evaluation."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from math import ceil, sqrt
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.ml.feature_engineering import prepare_surplus_dataset
from app.ml.preprocessing import LOCAL_TZ

TARGET = "initial_surplus_quantity"
FEATURE_NAMES = ["restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]
MIN_HISTORY = 7
MIN_TRAIN_SAMPLES = 10
MODEL_VERSION = "surplus-forecast-v1"


class InsufficientSurplusHistory(ValueError):
    """Raised when observed opening-stock history cannot support a forecast."""


def normalize_daily_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    required = {"restaurant_id", "local_date", TARGET}
    if not required.issubset(frame.columns):
        raise ValueError(f"Surplus data must contain {sorted(required)}")
    data = frame.copy()
    dates = pd.to_datetime(data.local_date, errors="coerce")
    if getattr(dates.dt, "tz", None) is not None:
        dates = dates.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)
    data["local_date"] = dates.dt.date
    data["restaurant_id"] = pd.to_numeric(data.restaurant_id, errors="coerce")
    data[TARGET] = pd.to_numeric(data[TARGET], errors="coerce")
    data = data.dropna(subset=["restaurant_id", "local_date", TARGET])
    data = data[np.isfinite(data[TARGET]) & (data[TARGET] >= 0)]
    if data.empty:
        return pd.DataFrame(columns=["restaurant_id", "local_date", "day_of_week", "month", "is_weekend", TARGET])
    data["restaurant_id"] = data.restaurant_id.astype(int)
    grouped = data.groupby(["restaurant_id", "local_date"], as_index=False).agg({TARGET: "sum"})
    dates = pd.to_datetime(grouped.local_date)
    grouped["day_of_week"] = dates.dt.dayofweek
    grouped["month"] = dates.dt.month
    grouped["is_weekend"] = (dates.dt.dayofweek >= 5).astype(int)
    return grouped.sort_values(["restaurant_id", "local_date"]).reset_index(drop=True)


def prepare_restaurant_surplus_dataset(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return normalize_daily_dataset(prepare_surplus_dataset(tables))


def feature_row(restaurant_id: int, day: Any, history: dict[Any, float]) -> dict[str, float | int]:
    target_day = pd.Timestamp(day).date()
    required_days = [target_day - timedelta(days=offset) for offset in range(7, 0, -1)]
    if any(item not in history for item in required_days):
        raise InsufficientSurplusHistory("Seven consecutive prior calendar days of observed or predicted surplus are required")
    values = [float(history[item]) for item in required_days]
    stamp = pd.Timestamp(target_day)
    return {"restaurant_id": int(restaurant_id), "day_of_week": stamp.dayofweek, "month": stamp.month,
            "is_weekend": int(stamp.dayofweek >= 5), "lag_1": values[-1], "lag_7": values[0],
            "rolling_mean_7": float(np.mean(values))}


def build_supervised_features(daily: pd.DataFrame) -> pd.DataFrame:
    data = normalize_daily_dataset(daily)
    rows = []
    for restaurant_id, group in data.groupby("restaurant_id"):
        history: dict[Any, float] = {}
        for row in group.itertuples(index=False):
            day = row.local_date
            if all(day - timedelta(days=offset) in history for offset in range(1, 8)):
                features = feature_row(restaurant_id, day, history)
                features[TARGET] = float(getattr(row, TARGET))
                features["local_date"] = day
                rows.append(features)
            history[day] = float(getattr(row, TARGET))
    return pd.DataFrame(rows, columns=["restaurant_id", "local_date", *FEATURE_NAMES[1:], TARGET])


def chronological_split(daily: pd.DataFrame, test_fraction: float = .2):
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    data = normalize_daily_dataset(daily)
    dates = sorted(data.local_date.unique())
    if len(dates) < 2:
        raise InsufficientSurplusHistory("At least two distinct dates are needed for a chronological holdout")
    test_days = max(1, ceil(len(dates) * test_fraction))
    cutoff = dates[-test_days]
    train, test = data[data.local_date < cutoff].copy(), data[data.local_date >= cutoff].copy()
    if train.empty or test.empty:
        raise InsufficientSurplusHistory("Cannot form non-empty chronological train and test periods")
    return train.reset_index(drop=True), test.reset_index(drop=True)


@dataclass
class HistoricalMeanSurplus:
    global_mean: float = 0.0
    restaurant_means: dict[int, float] = field(default_factory=dict)
    weekday_means: dict[tuple[int, int], float] = field(default_factory=dict)

    def fit(self, daily):
        data = normalize_daily_dataset(daily)
        if data.empty:
            raise InsufficientSurplusHistory("Cannot fit baseline without observed surplus")
        self.global_mean = float(data[TARGET].mean())
        self.restaurant_means = {int(k): float(v) for k, v in data.groupby("restaurant_id")[TARGET].mean().items()}
        self.weekday_means = {(int(r), int(w)): float(v) for (r, w), v in data.groupby(["restaurant_id", "day_of_week"])[TARGET].mean().items()}
        return self

    def predict_one(self, restaurant_id, features):
        return self.weekday_means.get((int(restaurant_id), int(features["day_of_week"])), self.restaurant_means.get(int(restaurant_id), self.global_mean))


def calculate_metrics(actual, predicted):
    if not actual:
        return {"mae": None, "rmse": None, "r2": None, "scored_samples": 0}
    y, p = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    return {"mae": float(mean_absolute_error(y, p)), "rmse": float(sqrt(mean_squared_error(y, p))),
            "r2": float(r2_score(y, p)) if len(y) > 1 and np.var(y) > 0 else None, "scored_samples": int(len(y))}


def _walk(model, train, test, baseline):
    histories = {}
    for rid, group in train.groupby("restaurant_id"):
        histories[int(rid)] = {r.local_date: float(getattr(r, TARGET)) for r in group.itertuples(index=False)}
    labels = {(int(r.restaurant_id), r.local_date): float(getattr(r, TARGET)) for r in test.itertuples(index=False)}
    actual, predicted = [], []
    for day in pd.date_range(min(test.local_date), max(test.local_date), freq="D").date:
        for rid in sorted(set(histories) | set(test.restaurant_id.astype(int))):
            history = histories.setdefault(rid, {})
            try:
                features = feature_row(rid, day, history)
            except InsufficientSurplusHistory:
                continue
            value = model.predict_one(rid, features) if baseline else float(model.predict(pd.DataFrame([features], columns=FEATURE_NAMES))[0])
            value = max(0.0, float(value))
            if (rid, day) in labels:
                actual.append(labels[(rid, day)])
                predicted.append(value)
            history[day] = value
    return actual, predicted


def train_and_evaluate(daily: pd.DataFrame, random_seed: int = 42):
    data = normalize_daily_dataset(daily)
    if data.empty:
        raise InsufficientSurplusHistory("No valid initial-stock observations are available")
    train, test = chronological_split(data)
    features = build_supervised_features(train)
    if len(features) < MIN_TRAIN_SAMPLES:
        raise InsufficientSurplusHistory(f"Need at least {MIN_TRAIN_SAMPLES} training rows with complete calendar lags; found {len(features)}")
    baseline = HistoricalMeanSurplus().fit(train)
    candidate = RandomForestRegressor(n_estimators=200, min_samples_leaf=2, random_state=random_seed, n_jobs=-1)
    candidate.fit(features[FEATURE_NAMES], features[TARGET])
    b_y, b_p = _walk(baseline, train, test, True)
    r_y, r_p = _walk(candidate, train, test, False)
    if not b_y or len(b_y) != len(r_y):
        raise InsufficientSurplusHistory("No comparable held-out observations with complete prior calendar history")
    metrics = {"historical_mean": calculate_metrics(b_y, b_p), "random_forest": calculate_metrics(r_y, r_p)}
    selected = "random_forest" if metrics["random_forest"]["mae"] < metrics["historical_mean"]["mae"] else "historical_mean"
    return {"model": candidate if selected == "random_forest" else baseline, "model_type": selected,
            "comparison_metrics": metrics, "training_daily": train, "testing_daily": test,
            "training_features": features, "test_scored_samples": metrics[selected]["scored_samples"], "feature_names": FEATURE_NAMES.copy()}
