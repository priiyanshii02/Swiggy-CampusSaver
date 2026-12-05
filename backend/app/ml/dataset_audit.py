"""Structured quality checks for explicitly sourced forecasting datasets."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def audit_dataset(frame: pd.DataFrame, *, kind: str, source: str) -> dict[str, Any]:
    if kind not in {"demand", "surplus"}:
        raise ValueError("kind must be demand or surplus")
    if source not in {"actual", "synthetic"}:
        raise ValueError("source must be actual or synthetic")
    target = "daily_booked_quantity" if kind == "demand" else "initial_surplus_quantity"
    required = ["restaurant_id", "local_date", target]
    missing_columns = [column for column in required if column not in frame.columns]
    data = frame.copy()
    missing_values = {column: int(data[column].isna().sum()) for column in data.columns}
    invalid_dates = int(pd.to_datetime(data.get("local_date", pd.Series(dtype=object)), errors="coerce").isna().sum()) if "local_date" in data else len(data)
    numeric_target = pd.to_numeric(data[target], errors="coerce") if target in data else pd.Series(dtype=float)
    invalid_targets = int((numeric_target.isna() | ~np.isfinite(numeric_target) | (numeric_target < 0)).sum())
    if "restaurant_id" in data:
        ids = pd.to_numeric(data.restaurant_id, errors="coerce")
        invalid_ids = int((ids.isna() | ~np.isfinite(ids)).sum())
    else:
        invalid_ids = len(data)
    valid_dates = pd.to_datetime(data.get("local_date", pd.Series(dtype=object)), errors="coerce").dropna()
    date_values = sorted(valid_dates.dt.date.unique()) if not valid_dates.empty else []
    target_values = numeric_target[np.isfinite(numeric_target)]
    duplicates = int(data.duplicated(["restaurant_id", "local_date"], keep="first").sum()) if {"restaurant_id", "local_date"}.issubset(data.columns) else 0
    missing_calendar = max(0, (date_values[-1] - date_values[0]).days + 1 - len(date_values)) if date_values else None
    counts_by_restaurant = data.groupby("restaurant_id", dropna=True).size().to_dict() if "restaurant_id" in data else {}
    return {
        "kind": kind, "dataset_source": source, "demonstration_only": source == "synthetic",
        "row_count": int(len(data)), "required_columns": required, "missing_required_columns": missing_columns,
        "missing_values": missing_values, "invalid_date_count": invalid_dates,
        "invalid_restaurant_id_count": invalid_ids, "duplicate_restaurant_date_count": duplicates,
        "invalid_target_count": invalid_targets, "date_coverage": {"start": str(date_values[0]) if date_values else None,
            "end": str(date_values[-1]) if date_values else None, "distinct_dates": len(date_values), "missing_calendar_dates": missing_calendar},
        "restaurant_coverage": {"count": len(counts_by_restaurant), "observations_by_restaurant": {str(k): int(v) for k, v in counts_by_restaurant.items()}},
        "target_distribution": {"min": float(target_values.min()) if len(target_values) else None,
            "max": float(target_values.max()) if len(target_values) else None,
            "mean": float(target_values.mean()) if len(target_values) else None,
            "zero_count": int((target_values == 0).sum()) if len(target_values) else 0},
        "feature_availability": {"provided": [name for name in ("restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7") if name in data.columns],
            "derived": [name for name in ("day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7") if name not in data.columns]},
        "sufficient_for_three_way_evaluation": len(date_values) >= 30 and len(data) >= 60,
        "status": "ok" if not missing_columns and invalid_dates == 0 and invalid_ids == 0 and invalid_targets == 0 else "quality_issues",
    }
