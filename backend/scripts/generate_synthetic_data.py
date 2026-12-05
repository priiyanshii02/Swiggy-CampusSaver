"""Generate clearly labelled, reproducible CSV examples (never DB inserts)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def generate(output_dir: Path, rows: int = 500, seed: int = 42) -> tuple[Path, Path]:
    if rows < 1:
        raise ValueError("rows must be at least 1")
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    start = pd.Timestamp("2025-01-01", tz="Asia/Kolkata")
    dates = start + pd.to_timedelta(rng.integers(0, 90, rows), unit="D")
    listings = rng.integers(1, 31, rows)
    restaurants = rng.integers(1, 9, rows)
    categories = rng.choice(["meals", "snacks", "beverages"], rows)
    demand = pd.DataFrame({"synthetic": True, "restaurant_id": restaurants, "listing_id": listings, "category": categories, "local_date": dates.date.astype(str), "booking_hour": rng.integers(8, 22, rows), "daily_booked_quantity": rng.poisson(4, rows)})
    regular = rng.uniform(40, 300, rows).round(2)
    discount = (regular * rng.uniform(.6, 1, rows)).round(2)
    surplus = pd.DataFrame({"synthetic": True, "listing_id": listings, "category": categories, "local_date": dates.date.astype(str), "regular_price": regular, "discounted_price": discount, "discount_percentage": ((regular-discount)/regular*100).round(2), "initial_surplus_quantity": rng.integers(1, 51, rows)})
    demand_path, surplus_path = output_dir / "synthetic_demand.csv", output_dir / "synthetic_surplus.csv"
    demand.to_csv(demand_path, index=False)
    surplus.to_csv(surplus_path, index=False)
    return demand_path, surplus_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "datasets" / "synthetic")
    args = parser.parse_args()
    for path in generate(args.output_dir, args.rows, args.seed):
        print(path)


if __name__ == "__main__":
    main()
