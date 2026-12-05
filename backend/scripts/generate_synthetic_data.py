"""Generate clearly labelled, reproducible CSV examples (never DB inserts)."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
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
    # Keep examples forecastable today while retaining deterministic values for
    # a fixed seed and evaluation date. This data remains synthetic and local.
    start = pd.Timestamp(date.today() - timedelta(days=89), tz="Asia/Kolkata")
    dates = start + pd.to_timedelta(rng.integers(0, 90, rows), unit="D")
    listings = rng.integers(1, 31, rows)
    restaurants = rng.integers(1, 9, rows)
    categories = rng.choice(["meals", "snacks", "beverages"], rows)
    demand = pd.DataFrame({"synthetic": True, "restaurant_id": restaurants, "listing_id": listings, "category": categories, "local_date": dates.date.astype(str), "booking_hour": rng.integers(8, 22, rows), "daily_booked_quantity": rng.poisson(4, rows)})
    regular = rng.uniform(40, 300, rows).round(2)
    discount = (regular * rng.uniform(.6, 1, rows)).round(2)
    # Surplus demonstration data has a complete daily calendar per restaurant,
    # allowing date-correct lag features without inventing zero-valued dates.
    surplus_dates = pd.date_range(start.date(), periods=90, freq="D")
    surplus_records = []
    for restaurant_id in range(1, 9):
        base = int(rng.integers(12, 40))
        for day_index, day in enumerate(surplus_dates):
            quantity = max(1, int(base + 5 * np.sin(day_index / 7) + rng.normal(0, 3)))
            surplus_records.append({"synthetic": True, "restaurant_id": restaurant_id,
                                    "local_date": day.date().isoformat(), "initial_surplus_quantity": quantity})
    surplus = pd.DataFrame(surplus_records)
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
