"""Explicitly train and persist a demand forecaster from actual or demo data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ml.data_loader import extract_ml_data
from app.ml.demand_forecasting import InsufficientDemandHistory, normalize_daily_dataset, prepare_restaurant_demand_dataset, train_and_evaluate
from app.ml.model_registry import save_artifact
from scripts.generate_synthetic_data import generate


def load_demand_data(source: str) -> pd.DataFrame:
    if source == "actual":
        return prepare_restaurant_demand_dataset(extract_ml_data())
    path = ROOT / "datasets" / "synthetic" / "synthetic_demand.csv"
    if not path.exists():
        generate(path.parent, rows=1000, seed=42)
    data = pd.read_csv(path)
    if "synthetic" not in data or "restaurant_id" not in data or not data["synthetic"].fillna(False).astype(bool).all():
        generate(path.parent, rows=1000, seed=42)
        data = pd.read_csv(path)
    return normalize_daily_dataset(data)


def train(source: str) -> dict:
    daily = load_demand_data(source)
    result = train_and_evaluate(daily)
    metadata = save_artifact(result, source)  # fixed source-specific trusted path
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("actual", "synthetic"), required=True)
    args = parser.parse_args()
    try:
        metadata = train(args.source)
    except InsufficientDemandHistory as exc:
        print(json.dumps({"status": "insufficient_data", "dataset_source": args.source, "detail": str(exc)}, indent=2))
        return 2
    except (RuntimeError, ValueError) as exc:
        print(json.dumps({"status": "training_failed", "dataset_source": args.source, "detail": str(exc)}, indent=2))
        return 2
    print(json.dumps({"status": "trained", **metadata}, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

