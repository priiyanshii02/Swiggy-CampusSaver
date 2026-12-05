import tempfile
import unittest
from unittest.mock import MagicMock, patch
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.demand_forecasting import (
    FEATURE_NAMES,
    HistoricalMeanForecaster,
    InsufficientDemandHistory,
    build_supervised_features,
    calculate_metrics,
    chronological_split,
    prepare_restaurant_demand_dataset,
    train_and_evaluate,
)
from app.ml.model_registry import ModelUnavailableError, load_artifact, save_artifact
from app.ml.feature_engineering import prepare_demand_dataset
from app.ml.data_loader import TABLE_COLUMNS
from app.services.demand_service import forecast_demand


def daily_rows(days=70, restaurants=3):
    start = date(2025, 1, 1)
    rows = []
    for restaurant_id in range(1, restaurants + 1):
        for offset in range(days):
            # Predictable, nonnegative sequence for deterministic pipeline tests.
            rows.append({
                "restaurant_id": restaurant_id,
                "local_date": start + timedelta(days=offset),
                "daily_booked_quantity": float(restaurant_id + offset % 7 + 1),
            })
    return pd.DataFrame(rows)


def extracted_tables():
    return {name: pd.DataFrame(columns=columns) for name, columns in TABLE_COLUMNS.items()}


class DemandForecastingTests(unittest.TestCase):
    def test_restaurant_aggregation_preserves_booking_target_semantics(self):
        tables = extracted_tables()
        stamp = pd.Timestamp("2025-01-01T20:00:00Z")
        tables["bookings"] = pd.DataFrame([
            {"booking_id": 1, "listing_id": 11, "quantity": 2, "unit_price": 5, "total_amount": 10, "status": "cancelled", "booking_date": stamp},
            {"booking_id": 2, "listing_id": 11, "quantity": 3, "unit_price": 5, "total_amount": 15, "status": "no_show", "booking_date": stamp},
            {"booking_id": 3, "listing_id": 12, "quantity": 4, "unit_price": 5, "total_amount": 20, "status": "completed", "booking_date": stamp},
        ])
        tables["food_listings"] = pd.DataFrame([
            {"listing_id": listing_id, "restaurant_id": 7, "food_name": "Meal", "category": "meals", "available_quantity": 10, "regular_price": 8, "discounted_price": 6, "pickup_start_time": "12:00", "pickup_end_time": "13:00", "location": "North", "status": "published", "created_at": stamp}
            for listing_id in (11, 12)
        ])
        result = prepare_restaurant_demand_dataset(tables)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0].daily_booked_quantity, 9)
        self.assertEqual(result.iloc[0].restaurant_id, 7)
        self.assertEqual(result.iloc[0].local_date, date(2025, 1, 2))

    def test_lag_rolling_and_calendar_features_use_only_prior_observations(self):
        data = daily_rows(days=10, restaurants=1)
        features = build_supervised_features(data)
        eighth = features.iloc[0]
        self.assertEqual(eighth.lag_1, 8.0)
        self.assertEqual(eighth.lag_7, 2.0)
        self.assertEqual(eighth.rolling_mean_7, 5.0)
        self.assertEqual(eighth.daily_booked_quantity, 2.0)
        changed = data.copy()
        changed.loc[changed.local_date == date(2025, 1, 10), "daily_booked_quantity"] = 999
        changed_features = build_supervised_features(changed)
        self.assertEqual(features.iloc[0][FEATURE_NAMES[1:]].to_dict(), changed_features.iloc[0][FEATURE_NAMES[1:]].to_dict())

    def test_missing_dates_are_not_filled_with_zero_and_empty_is_schemaful(self):
        data = daily_rows(days=12, restaurants=1).drop(index=[2, 3, 4]).reset_index(drop=True)
        features = build_supervised_features(data)
        self.assertTrue(set(features.local_date).issubset(set(data.local_date)))
        self.assertFalse((features.daily_booked_quantity == 0).any())
        empty = prepare_restaurant_demand_dataset(extracted_tables())
        self.assertEqual(len(empty), 0)
        with self.assertRaises(InsufficientDemandHistory):
            train_and_evaluate(empty)

    def test_chronological_split_has_no_date_overlap(self):
        train, test = chronological_split(daily_rows(days=20, restaurants=2), test_fraction=0.25)
        self.assertLess(max(train.local_date), min(test.local_date))
        self.assertEqual(set(train.local_date) & set(test.local_date), set())
        with self.assertRaises(InsufficientDemandHistory):
            chronological_split(daily_rows(days=1, restaurants=1))

    def test_training_compares_baseline_and_random_forest_chronologically(self):
        trained = train_and_evaluate(daily_rows())
        self.assertIn(trained["model_type"], {"historical_mean", "random_forest"})
        self.assertEqual(set(trained["comparison_metrics"]), {"historical_mean", "random_forest"})
        for metrics in trained["comparison_metrics"].values():
            self.assertIsNotNone(metrics["mae"])
            self.assertGreaterEqual(metrics["rmse"], 0)
            self.assertGreater(metrics["scored_samples"], 0)
        self.assertTrue(max(trained["training_daily"].local_date) < min(trained["testing_daily"].local_date))
        if trained["model_type"] == "historical_mean":
            self.assertIsInstance(trained["model"], HistoricalMeanForecaster)
        else:
            self.assertTrue(hasattr(trained["model"], "predict"))

    def test_baseline_can_win_when_candidate_does_not_improve_heldout_mae(self):
        data = daily_rows(days=40, restaurants=1)
        data["daily_booked_quantity"] = 5.0
        trained = train_and_evaluate(data)
        self.assertEqual(trained["model_type"], "historical_mean")
        self.assertEqual(trained["comparison_metrics"]["historical_mean"]["mae"], 0.0)

    def test_metrics_r2_is_omitted_when_not_mathematically_defined(self):
        metrics = calculate_metrics([2.0], [3.0])
        self.assertEqual(metrics["mae"], 1.0)
        self.assertEqual(metrics["rmse"], 1.0)
        self.assertIsNone(metrics["r2"])

    def test_artifact_persistence_is_source_separated_and_labelled(self):
        trained = train_and_evaluate(daily_rows())
        with tempfile.TemporaryDirectory() as directory:
            metadata = save_artifact(trained, "synthetic", root=Path(directory))
            self.assertTrue(metadata["demonstration_only"])
            model, loaded = load_artifact("synthetic", root=Path(directory))
            self.assertEqual(loaded["dataset_source"], "synthetic")
            self.assertTrue(hasattr(model, "predict") or isinstance(model, HistoricalMeanForecaster))
            with self.assertRaises(ModelUnavailableError):
                load_artifact("actual", root=Path(directory))

    def test_forecast_is_nonnegative_and_multiday_lags_use_prior_predictions(self):
        class LagEcho:
            def predict(self, features):
                return features["lag_1"].to_numpy() + 1

        history = pd.DataFrame({
            "restaurant_id": [9] * 7,
            "local_date": [date.today() - timedelta(days=offset) for offset in range(7, 0, -1)],
            "daily_booked_quantity": [float(value) for value in range(1, 8)],
        })
        with patch("app.services.demand_service.load_artifact", return_value=(LagEcho(), {"dataset_source": "synthetic"})), patch("app.services.demand_service._history_for_source", return_value=history):
            result = forecast_demand(restaurant_id=9, start_date=date.today() + timedelta(days=1), horizon=3, source="synthetic", db=MagicMock())
        self.assertEqual([item["predicted_booked_quantity"] for item in result["forecasts"]], [8.0, 9.0, 10.0])
        self.assertTrue(result["demonstration_only"])

    def test_negative_forecasts_are_clamped_and_inputs_validated(self):
        class NegativeModel:
            def predict(self, features):
                return np.full(len(features), -10.0)

        history = pd.DataFrame({"restaurant_id": [9] * 7, "local_date": [date.today() - timedelta(days=i) for i in range(7, 0, -1)], "daily_booked_quantity": [1.0] * 7})
        with patch("app.services.demand_service.load_artifact", return_value=(NegativeModel(), {"dataset_source": "actual"})), patch("app.services.demand_service._history_for_source", return_value=history):
            result = forecast_demand(restaurant_id=9, start_date=date.today() + timedelta(days=1), horizon=2, source="actual", db=MagicMock())
        self.assertEqual([item["predicted_booked_quantity"] for item in result["forecasts"]], [0.0, 0.0])
        with self.assertRaises(ValueError):
            forecast_demand(restaurant_id=9, start_date=date.today() - timedelta(days=1), horizon=1, source="actual", db=MagicMock())
        with self.assertRaises(ValueError):
            forecast_demand(restaurant_id=9, start_date=date.today(), horizon=31, source="actual", db=MagicMock())


if __name__ == "__main__":
    unittest.main()

