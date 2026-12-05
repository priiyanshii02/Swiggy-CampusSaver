"""Chronological evaluation primitives; date partitions never split a day."""
from __future__ import annotations

from typing import Any

import pandas as pd


def chronological_partitions(frame: pd.DataFrame, *, date_column: str = "local_date",
                             train_fraction: float = .70, validation_fraction: float = .15) -> dict[str, Any]:
    if train_fraction <= 0 or validation_fraction <= 0 or train_fraction + validation_fraction >= 1:
        raise ValueError("train and validation fractions must be positive and leave a test period")
    dates = sorted(pd.to_datetime(frame[date_column], errors="coerce").dropna().dt.date.unique())
    if len(dates) < 3:
        return {"status": "insufficient_data", "reason": "At least three distinct calendar dates are required.",
                "training": frame.iloc[0:0].copy(), "validation": frame.iloc[0:0].copy(), "testing": frame.iloc[0:0].copy()}
    train_end = max(1, int(len(dates) * train_fraction))
    validation_end = max(train_end + 1, int(len(dates) * (train_fraction + validation_fraction)))
    validation_end = min(validation_end, len(dates) - 1)
    train_dates, validation_dates, test_dates = set(dates[:train_end]), set(dates[train_end:validation_end]), set(dates[validation_end:])
    parsed = pd.to_datetime(frame[date_column], errors="coerce").dt.date
    partitions = {name: frame.loc[parsed.isin(selected)].copy().reset_index(drop=True)
                  for name, selected in (("training", train_dates), ("validation", validation_dates), ("testing", test_dates))}
    result = {"status": "ok", **partitions, "dates": {name: {"start": str(min(selected)), "end": str(max(selected)), "count": len(selected)}
          for name, selected in (("training", train_dates), ("validation", validation_dates), ("testing", test_dates))}}
    return result


def metric_summary(actual: list[float], predicted: list[float]) -> dict[str, Any]:
    from app.ml.demand_forecasting import calculate_metrics
    return calculate_metrics(actual, predicted)


def evaluate_rolling_horizons(model: Any, baseline: Any, history: pd.DataFrame, testing: pd.DataFrame,
                              *, kind: str, horizons: tuple[int, ...] = (1, 7, 14, 30)) -> dict[str, Any]:
    """Score endpoint lead times with a fixed fitted model and recursive paths.

    Each rolling origin may use observed test labels strictly before that origin,
    as in rolling-origin backtesting. Values after the origin are always model
    predictions. Only final-test labels are scored.
    """
    import numpy as np
    from datetime import timedelta
    from app.ml.demand_forecasting import TARGET as DEMAND_TARGET, feature_row as demand_feature
    from app.ml.surplus_prediction import TARGET as SURPLUS_TARGET, feature_row as surplus_feature

    if kind not in {"demand", "surplus"}:
        raise ValueError("kind must be demand or surplus")
    target = DEMAND_TARGET if kind == "demand" else SURPLUS_TARGET
    if testing.empty:
        return {f"{h}_day": {"status": "unavailable", "reason": "Final test partition is empty."} for h in horizons}
    test_dates = sorted(testing.local_date.unique())
    first_test, last_test = min(test_dates), max(test_dates)
    labels = {(int(row.restaurant_id), row.local_date): float(getattr(row, target)) for row in testing.itertuples(index=False)}
    all_restaurants = sorted(set(history.restaurant_id.astype(int)) | set(testing.restaurant_id.astype(int)))
    result: dict[str, Any] = {}
    for horizon in horizons:
        actuals: dict[str, list[float]] = {"historical_mean": [], "selected_model": []}
        predictions: dict[str, list[float]] = {"historical_mean": [], "selected_model": []}
        origins = [first_test - timedelta(days=1) + timedelta(days=i)
                   for i in range(max(0, (last_test - first_test).days + 1 - horizon + 1))]
        scored_origins: set[str] = set()
        possible = 0
        for origin in origins:
            known = pd.concat([history, testing[testing.local_date <= origin]], ignore_index=True)
            histories: dict[int, Any] = {}
            for rid, group in known.groupby("restaurant_id"):
                ordered = group.sort_values("local_date")
                if kind == "demand":
                    histories[int(rid)] = ordered[target].astype(float).tolist()
                else:
                    histories[int(rid)] = {row.local_date: float(getattr(row, target)) for row in ordered.itertuples(index=False)}
            for lead in range(1, horizon + 1):
                forecast_day = origin + timedelta(days=lead)
                rows, row_ids = [], []
                base_values: dict[int, float] = {}
                for rid in all_restaurants:
                    values = histories.setdefault(rid, [] if kind == "demand" else {})
                    try:
                        features = demand_feature(rid, forecast_day, values) if kind == "demand" else surplus_feature(rid, forecast_day, values)
                    except (ValueError, KeyError):
                        continue
                    base_values[rid] = max(0.0, float(baseline.predict_one(rid, features)))
                    rows.append(features)
                    row_ids.append(rid)
                model_values: dict[int, float] = {}
                if rows and hasattr(model, "predict"):
                    frame = pd.DataFrame(rows, columns=(
                        ["restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]
                    ))
                    predicted = np.maximum(0.0, np.asarray(model.predict(frame), dtype=float).reshape(-1))
                    model_values = {rid: float(value) for rid, value in zip(row_ids, predicted)}
                elif rows:
                    model_values = dict(base_values)
                if lead == horizon:
                    for rid in all_restaurants:
                        key = (rid, forecast_day)
                        if key in labels:
                            possible += 1
                            if rid in base_values and rid in model_values:
                                actuals["historical_mean"].append(labels[key])
                                predictions["historical_mean"].append(base_values[rid])
                                actuals["selected_model"].append(labels[key])
                                predictions["selected_model"].append(model_values[rid])
                                scored_origins.add(str(origin))
                for rid, value in model_values.items():
                    if kind == "demand":
                        histories[rid].append(value)
                    else:
                        histories[rid][forecast_day] = value
        if not possible or not actuals["selected_model"]:
            result[f"{horizon}_day"] = {"status": "unavailable", "reason": "Insufficient final-test coverage and prior history for this lead time.",
                                         "sample_count": 0, "origin_count": 0}
            continue
        result[f"{horizon}_day"] = {"status": "measured", "origin_count": len(scored_origins),
            "sample_count": len(actuals["selected_model"]), "forecast_coverage": len(actuals["selected_model"]) / possible,
            "historical_mean": metric_summary(actuals["historical_mean"], predictions["historical_mean"]),
            "selected_model": metric_summary(actuals["selected_model"], predictions["selected_model"])}
    return result
