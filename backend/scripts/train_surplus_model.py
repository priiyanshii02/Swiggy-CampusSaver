"""Explicitly train a listed-surplus forecast from actual or demo observations."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from app.ml.data_loader import extract_ml_data
from app.ml.model_registry import save_surplus_artifact
from app.ml.surplus_prediction import InsufficientSurplusHistory, normalize_daily_dataset, prepare_restaurant_surplus_dataset, train_and_evaluate
from scripts.generate_synthetic_data import generate


def load_surplus_data(source: str) -> pd.DataFrame:
    if source == "actual":
        return prepare_restaurant_surplus_dataset(extract_ml_data())
    path = ROOT / "datasets" / "synthetic" / "synthetic_surplus.csv"
    if not path.exists():
        generate(path.parent, rows=1000, seed=42)
    frame = pd.read_csv(path)
    if "synthetic" not in frame or "restaurant_id" not in frame or not frame.synthetic.fillna(False).astype(bool).all():
        generate(path.parent, rows=1000, seed=42)
        frame = pd.read_csv(path)
    return normalize_daily_dataset(frame)


def train(source: str) -> dict:
    return save_surplus_artifact(train_and_evaluate(load_surplus_data(source)), source)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("actual", "synthetic"), required=True)
    args = parser.parse_args()
    try:
        metadata = train(args.source)
    except InsufficientSurplusHistory as exc:
        print(json.dumps({"status": "insufficient_data", "dataset_source": args.source, "detail": str(exc)}, indent=2))
        return 2
    except (RuntimeError, ValueError) as exc:
        print(json.dumps({"status": "training_failed", "dataset_source": args.source, "detail": str(exc)}, indent=2))
        return 2
    print(json.dumps({"status": "trained", **metadata}, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
