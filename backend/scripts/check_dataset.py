"""Inspect available historical data without exporting sensitive records."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ml.data_loader import extract_ml_data
from app.ml.feature_engineering import prepare_demand_dataset, prepare_surplus_dataset


def inspect(tables: dict[str, pd.DataFrame]) -> dict:
    source_counts = {name: len(frame) for name, frame in tables.items()}
    missing = {name: {column: int(count) for column, count in frame.isna().sum().items()} for name, frame in tables.items()}
    columns = {name: list(frame.columns) for name, frame in tables.items()}
    timestamps = []
    for name, col in (("bookings", "booking_date"), ("inventory_movements", "created_at"), ("events", "event_date")):
        if col in tables.get(name, pd.DataFrame()):
            values = pd.to_datetime(tables[name][col], errors="coerce", utc=True).dropna()
            if not values.empty:
                timestamps.extend(values.tolist())
    dates = pd.to_datetime(timestamps, utc=True) if timestamps else pd.DatetimeIndex([], tz="UTC")
    distinct_days = len(set(dates.tz_convert("Asia/Kolkata").date)) if len(dates) else 0
    demand = prepare_demand_dataset(tables)
    surplus = prepare_surplus_dataset(tables)
    # A modest data-readiness gate, not a guarantee of model quality.
    sufficient = len(demand) >= 30 and demand["local_date"].nunique() >= 14 and len(surplus) >= 30
    return {
        "record_counts": source_counts,
        "available_columns": columns,
        "missing_values": missing,
        "historical_date_range": {"start": str(dates.min()) if len(dates) else None, "end": str(dates.max()) if len(dates) else None},
        "distinct_historical_days": distinct_days,
        "prepared_counts": {"demand_rows": len(demand), "surplus_rows": len(surplus)},
        "sufficient_for_initial_model_development": sufficient,
        "readiness_note": "Readiness is a minimum-volume heuristic; it does not establish representativeness or unconstrained demand.",
    }


def main() -> None:
    try:
        tables = extract_ml_data()
    except RuntimeError as exc:
        print(json.dumps({"error": str(exc), "record_counts": {}, "sufficient_for_initial_model_development": False}, indent=2))
        return
    print(json.dumps(inspect(tables), indent=2, default=str))


if __name__ == "__main__":
    main()
