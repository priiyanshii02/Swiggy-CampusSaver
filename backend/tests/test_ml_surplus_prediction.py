import unittest
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from app.ml.data_loader import TABLE_COLUMNS
from app.ml.feature_engineering import prepare_surplus_dataset
from app.ml.surplus_prediction import (FEATURE_NAMES, HistoricalMeanSurplus, InsufficientSurplusHistory,
    build_supervised_features, chronological_split, feature_row, normalize_daily_dataset, train_and_evaluate)
from app.ml.model_registry import ModelUnavailableError, load_surplus_artifact, save_surplus_artifact
from app.services.surplus_service import forecast_surplus


def empty_tables():
    return {name: pd.DataFrame(columns=cols) for name, cols in TABLE_COLUMNS.items()}


def daily_data(days=90):
    start = date(2025, 1, 1)
    return pd.DataFrame([{"restaurant_id": rid, "local_date": start + timedelta(days=i),
                          "initial_surplus_quantity": float(rid * 2 + i % 7)}
                         for rid in range(1, 4) for i in range(days)])


class SurplusPredictionTests(unittest.TestCase):
    def test_extract_aggregates_local_initial_stock_and_deduplicates_movement_ids(self):
        tables = empty_tables()
        stamp = pd.Timestamp("2025-01-01T20:00:00Z")  # Jan 2 in Kolkata
        movement = {"movement_id": 1, "listing_id": 10, "movement_type": "initial_stock", "previous_quantity": 0,
                    "new_quantity": 8, "quantity_change": 8, "created_at": stamp}
        tables["inventory_movements"] = pd.DataFrame([movement, movement,
            {**movement, "movement_id": 2, "listing_id": 11, "new_quantity": 4, "quantity_change": 4},
            {**movement, "movement_id": 3, "movement_type": "manual_adjustment", "new_quantity": 500, "quantity_change": 500},
            {**movement, "movement_id": 4, "movement_type": "booking_reserved", "new_quantity": 1, "quantity_change": 1}])
        tables["food_listings"] = pd.DataFrame([{"listing_id": listing, "restaurant_id": 7, "available_quantity": available,
                                                  "regular_price": 10, "discounted_price": 8}
                                                 for listing, available in ((10, 0), (11, 999))])
        result = prepare_surplus_dataset(tables)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0].local_date, date(2025, 1, 2))
        self.assertEqual(result.iloc[0].initial_surplus_quantity, 12)
        self.assertNotIn("available_quantity", result)

    def test_invalid_and_missing_targets_are_excluded_and_empty_is_schemaful(self):
        frame = normalize_daily_dataset(pd.DataFrame({"restaurant_id": [1, 1, 1], "local_date": ["2025-01-01"] * 3,
                                                       "initial_surplus_quantity": [2, -1, "bad"]}))
        self.assertEqual(len(frame), 1)
        self.assertEqual(frame.iloc[0].initial_surplus_quantity, 2)
        self.assertEqual(len(prepare_surplus_dataset(empty_tables())), 0)
        with self.assertRaises(InsufficientSurplusHistory):
            train_and_evaluate(pd.DataFrame(columns=["restaurant_id", "local_date", "initial_surplus_quantity"]))

    def test_calendar_lags_require_actual_prior_dates(self):
        data = daily_data(10)
        features = build_supervised_features(data[data.restaurant_id == 1])
        row = features.iloc[0]
        self.assertEqual(row.lag_1, 8)
        self.assertEqual(row.lag_7, 2)
        self.assertEqual(row.rolling_mean_7, 5)
        gap = data[(data.restaurant_id == 1) & (data.local_date != date(2025, 1, 4))]
        self.assertNotIn(date(2025, 1, 9), set(build_supervised_features(gap).local_date))
        with self.assertRaises(InsufficientSurplusHistory):
            feature_row(1, date(2025, 1, 10), {date(2025, 1, 9): 1})

    def test_chronological_split_and_model_comparison(self):
        train, test = chronological_split(daily_data())
        self.assertLess(max(train.local_date), min(test.local_date))
        result = train_and_evaluate(daily_data())
        self.assertIn(result["model_type"], {"historical_mean", "random_forest"})
        self.assertEqual(set(result["comparison_metrics"]), {"historical_mean", "random_forest"})
        self.assertEqual(result["feature_names"], FEATURE_NAMES)
        self.assertIsInstance(result["model"], (HistoricalMeanSurplus,)) if result["model_type"] == "historical_mean" else self.assertTrue(hasattr(result["model"], "predict"))

    def test_artifacts_are_separate_and_synthetic_forecasts_are_recursive(self):
        training = train_and_evaluate(daily_data())
        with tempfile.TemporaryDirectory() as directory:
            metadata = save_surplus_artifact(training, "synthetic", root=Path(directory))
            self.assertTrue(metadata["demonstration_only"])
            _, loaded = load_surplus_artifact("synthetic", root=Path(directory))
            self.assertEqual(loaded["dataset_source"], "synthetic")
            with self.assertRaises(ModelUnavailableError):
                load_surplus_artifact("actual", root=Path(directory))
        class Echo:
            def predict(self, features):
                return features.lag_1.to_numpy() - 20
        history = daily_data(days=7)
        history["local_date"] = [date.today() + timedelta(days=i - 7) for i in range(len(history))]
        history = history[history.restaurant_id == 1]
        with patch("app.services.surplus_service.load_surplus_artifact", return_value=(Echo(), {"dataset_source": "synthetic"})) as _, patch("app.services.surplus_service._history", return_value=history):
            result = forecast_surplus(restaurant_id=1, start_date=date.today(), horizon=2, source="synthetic", db=None)
        self.assertEqual([x["predicted_surplus_quantity"] for x in result["forecasts"]], [0.0, 0.0])
        self.assertTrue(result["demonstration_only"])


if __name__ == "__main__":
    unittest.main()
