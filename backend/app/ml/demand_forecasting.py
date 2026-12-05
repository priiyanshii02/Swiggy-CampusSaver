"""Chronological demand data preparation, training, and walk-forward evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, sqrt
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.ml.feature_engineering import prepare_demand_dataset
from app.ml.preprocessing import LOCAL_TZ

TARGET = "daily_booked_quantity"
FEATURE_NAMES = ["restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]
MIN_HISTORY = 7
MIN_TRAIN_SAMPLES = 10
RANDOM_SEED = 42
MODEL_VERSION = "demand-forecast-v1"


class InsufficientDemandHistory(ValueError):
    """Raised when there is not enough observed history to forecast reliably."""


def prepare_restaurant_demand_dataset(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Aggregate Module 1 observed booking targets by restaurant and local day.

    Only dates with recorded bookings are included. Missing dates remain
    unknown; this schema cannot prove that a restaurant had active listings or
    available stock on each absent date.
    """
    listing_days = prepare_demand_dataset(tables)
    columns = ["restaurant_id", "local_date", "day_of_week", "month", "is_weekend", TARGET]
    if listing_days.empty or "restaurant_id" not in listing_days:
        return pd.DataFrame(columns=columns)
    data = listing_days.dropna(subset=["restaurant_id", "local_date", TARGET]).copy()
    if data.empty:
        return pd.DataFrame(columns=columns)
    data["restaurant_id"] = pd.to_numeric(data["restaurant_id"], errors="coerce")
    data[TARGET] = pd.to_numeric(data[TARGET], errors="coerce")
    data = data.dropna(subset=["restaurant_id", TARGET])
    grouped = data.groupby(["restaurant_id", "local_date"], as_index=False).agg(
        daily_booked_quantity=(TARGET, "sum"),
        day_of_week=("day_of_week", "first"),
        month=("month", "first"),
        is_weekend=("is_weekend", "first"),
    )
    return grouped[columns].sort_values(["restaurant_id", "local_date"]).reset_index(drop=True)


def normalize_daily_dataset(frame: pd.DataFrame) -> pd.DataFrame:
    required = {"restaurant_id", "local_date", TARGET}
    if not required.issubset(frame.columns):
        raise ValueError(f"Demand data must contain {sorted(required)}")
    data = frame.copy()
    dates = pd.to_datetime(data["local_date"], errors="coerce")
    if getattr(dates.dt, "tz", None) is not None:
        dates = dates.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)
    data["local_date"] = dates.dt.date
    data["restaurant_id"] = pd.to_numeric(data["restaurant_id"], errors="coerce")
    data[TARGET] = pd.to_numeric(data[TARGET], errors="coerce")
    data = data.dropna(subset=["restaurant_id", "local_date", TARGET])
    data = data[(data[TARGET] >= 0) & np.isfinite(data[TARGET])]
    if data.empty:
        return pd.DataFrame(columns=["restaurant_id", "local_date", "day_of_week", "month", "is_weekend", TARGET])
    data["restaurant_id"] = data["restaurant_id"].astype(int)
    data["day_of_week"] = pd.to_datetime(data["local_date"]).dt.dayofweek
    data["month"] = pd.to_datetime(data["local_date"]).dt.month
    data["is_weekend"] = (data["day_of_week"] >= 5).astype(int)
    daily = data.groupby(["restaurant_id", "local_date"], as_index=False).agg({TARGET: "sum", "day_of_week": "first", "month": "first", "is_weekend": "first"})
    return daily.sort_values(["restaurant_id", "local_date"]).reset_index(drop=True)


def feature_row(restaurant_id: int, day: Any, history: list[float]) -> dict[str, float | int]:
    parsed_day = pd.Timestamp(day)
    if len(history) < MIN_HISTORY:
        raise InsufficientDemandHistory(f"At least {MIN_HISTORY} prior observed or forecast days are required")
    prior = history[-MIN_HISTORY:]
    return {
        "restaurant_id": int(restaurant_id),
        "day_of_week": int(parsed_day.dayofweek),
        "month": int(parsed_day.month),
        "is_weekend": int(parsed_day.dayofweek >= 5),
        "lag_1": float(prior[-1]),
        "lag_7": float(prior[0]),
        "rolling_mean_7": float(np.mean(prior)),
    }


def build_supervised_features(daily: pd.DataFrame, min_history: int = MIN_HISTORY) -> pd.DataFrame:
    """Create features from prior observed rows only; never fill absent days."""
    data = normalize_daily_dataset(daily)
    if data.empty:
        return pd.DataFrame(columns=["restaurant_id", "local_date", *FEATURE_NAMES[1:], TARGET])
    rows: list[dict[str, Any]] = []
    for restaurant_id, group in data.groupby("restaurant_id", sort=True):
        history: list[float] = []
        for row in group.itertuples(index=False):
            if len(history) >= min_history:
                features = feature_row(restaurant_id, row.local_date, history)
                features[TARGET] = float(getattr(row, TARGET))
                features["local_date"] = row.local_date
                rows.append(features)
            history.append(float(getattr(row, TARGET)))
    return pd.DataFrame(rows, columns=["restaurant_id", "local_date", *FEATURE_NAMES[1:], TARGET])


def chronological_split(daily: pd.DataFrame, test_fraction: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split by distinct calendar dates so same-day restaurants stay together."""
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    data = normalize_daily_dataset(daily)
    dates = sorted(data["local_date"].unique())
    if len(dates) < 2:
        raise InsufficientDemandHistory("At least two distinct historical dates are needed for a chronological holdout")
    test_days = max(1, ceil(len(dates) * test_fraction))
    if test_days >= len(dates):
        test_days = 1
    cutoff = dates[-test_days]
    train = data[data.local_date < cutoff].reset_index(drop=True)
    test = data[data.local_date >= cutoff].reset_index(drop=True)
    if train.empty or test.empty:
        raise InsufficientDemandHistory("The data cannot form non-empty chronological training and test periods")
    return train, test


@dataclass
class HistoricalMeanForecaster:
    """Seasonal historical mean with restaurant and global fallback."""

    global_mean: float = 0.0
    restaurant_means: dict[int, float] = field(default_factory=dict)
    weekday_means: dict[tuple[int, int], float] = field(default_factory=dict)

    def fit(self, daily: pd.DataFrame) -> "HistoricalMeanForecaster":
        data = normalize_daily_dataset(daily)
        if data.empty:
            raise InsufficientDemandHistory("Cannot fit baseline without observed demand")
        self.global_mean = float(data[TARGET].mean())
        self.restaurant_means = {int(key): float(value) for key, value in data.groupby("restaurant_id")[TARGET].mean().items()}
        self.weekday_means = {(int(restaurant), int(weekday)): float(value) for (restaurant, weekday), value in data.groupby(["restaurant_id", "day_of_week"])[TARGET].mean().items()}
        return self

    def predict_one(self, restaurant_id: int, features: dict[str, Any]) -> float:
        return self.weekday_means.get((int(restaurant_id), int(features["day_of_week"])), self.restaurant_means.get(int(restaurant_id), self.global_mean))


def calculate_metrics(actual: list[float], predicted: list[float]) -> dict[str, float | None]:
    if not actual:
        return {"mae": None, "rmse": None, "r2": None, "scored_samples": 0}
    y_true = np.asarray(actual, dtype=float)
    y_pred = np.asarray(predicted, dtype=float)
    r2: float | None = None
    if len(y_true) > 1 and np.var(y_true) > 0:
        r2 = float(r2_score(y_true, y_pred))
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(sqrt(mean_squared_error(y_true, y_pred))),
        "r2": r2,
        "scored_samples": int(len(y_true)),
    }


def _walk_forward_predictions(model: Any, train: pd.DataFrame, test: pd.DataFrame, *, baseline: bool) -> tuple[list[float], list[float]]:
    """Predict every test calendar day recursively, then score only observed labels."""
    histories: dict[int, list[float]] = {}
    for restaurant_id, group in train.groupby("restaurant_id"):
        histories[int(restaurant_id)] = group.sort_values("local_date")[TARGET].astype(float).tolist()
    actuals: list[float] = []
    predictions: list[float] = []
    labels = {(int(row.restaurant_id), row.local_date): float(getattr(row, TARGET)) for row in test.itertuples(index=False)}
    restaurants = sorted(set(histories) | set(test.restaurant_id.astype(int)))
    first_test_day = min(test.local_date)
    last_test_day = max(test.local_date)
    for day in pd.date_range(first_test_day, last_test_day, freq="D").date:
        day_predictions: dict[int, float] = {}
        for restaurant_id in restaurants:
            history = histories.setdefault(restaurant_id, [])
            if len(history) < MIN_HISTORY:
                continue
            features = feature_row(restaurant_id, day, history)
            if baseline:
                value = model.predict_one(restaurant_id, features)
            else:
                value = float(model.predict(pd.DataFrame([features], columns=FEATURE_NAMES))[0])
            day_predictions[restaurant_id] = max(0.0, float(value))
            key = (restaurant_id, day)
            if key in labels:
                actuals.append(labels[key])
                predictions.append(day_predictions[restaurant_id])
        # Feed predictions, never held-out actual values, into later test days.
        for restaurant_id, value in day_predictions.items():
            histories[restaurant_id].append(value)
    return actuals, predictions


def train_and_evaluate(daily: pd.DataFrame, *, random_seed: int = RANDOM_SEED) -> dict[str, Any]:
    data = normalize_daily_dataset(daily)
    if data.empty:
        raise InsufficientDemandHistory("No valid restaurant-day booking observations are available")
    train, test = chronological_split(data)
    train_features = build_supervised_features(train)
    if len(train_features) < MIN_TRAIN_SAMPLES:
        raise InsufficientDemandHistory(
            f"Need at least {MIN_TRAIN_SAMPLES} training rows after lag construction; found {len(train_features)}"
        )
    baseline = HistoricalMeanForecaster().fit(train)
    candidate = RandomForestRegressor(
        n_estimators=200,
        min_samples_leaf=2,
        random_state=random_seed,
        n_jobs=-1,
    )
    candidate.fit(train_features[FEATURE_NAMES], train_features[TARGET])

    baseline_actual, baseline_predicted = _walk_forward_predictions(baseline, train, test, baseline=True)
    candidate_actual, candidate_predicted = _walk_forward_predictions(candidate, train, test, baseline=False)
    # Both models score the same observed restaurant-days.
    if not baseline_actual or len(baseline_actual) != len(candidate_actual):
        raise InsufficientDemandHistory("No comparable held-out observations can be scored")
    metrics = {
        "historical_mean": calculate_metrics(baseline_actual, baseline_predicted),
        "random_forest": calculate_metrics(candidate_actual, candidate_predicted),
    }
    # Baseline wins ties; RF is selected only when its held-out MAE is lower.
    selected_name = "historical_mean"
    selected_model: Any = baseline
    rf_mae = metrics["random_forest"]["mae"]
    baseline_mae = metrics["historical_mean"]["mae"]
    if rf_mae is not None and baseline_mae is not None and rf_mae < baseline_mae:
        selected_name, selected_model = "random_forest", candidate
    return {
        "model": selected_model,
        "model_type": selected_name,
        "comparison_metrics": metrics,
        "training_daily": train,
        "testing_daily": test,
        "training_features": train_features,
        "test_scored_samples": metrics[selected_name]["scored_samples"],
        "feature_names": FEATURE_NAMES.copy(),
    }
