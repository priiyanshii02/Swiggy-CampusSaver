import unittest
from datetime import datetime, timezone
from decimal import Decimal

from app.ml.dynamic_pricing import (DEFAULT_POLICY, PricingInputError, PricingPolicy,
    forecast_eligibility, inventory_adjustment, recommend_price, time_adjustment)


class DynamicPricingTests(unittest.TestCase):
    def test_time_band_boundaries(self):
        expected = {241: 0, 240: 5, 120: 5, 119.99: 10, 60: 10, 59.99: 15,
                    30: 15, 29.99: 20, .1: 20, 0: 0, -1: 0}
        for minutes, pct in expected.items():
            with self.subTest(minutes=minutes):
                self.assertEqual(time_adjustment(minutes), pct)

    def test_inventory_thresholds_and_combined_cap(self):
        self.assertEqual([inventory_adjustment(qty) for qty in (1, 9, 10, 19, 20)], [0, 0, 5, 5, 10])
        result = recommend_price(regular_price="100", current_discounted_price="90", available_quantity=20, minutes_remaining=20)
        self.assertEqual(result["combined_additional_discount_percent"], 30)
        self.assertEqual(result["recommended_price"], Decimal("63.00"))

    def test_floor_current_below_floor_decimal_rounding_and_zero_price(self):
        floor_case = recommend_price(regular_price="100", current_discounted_price="40", available_quantity=20, minutes_remaining=20)
        self.assertEqual(floor_case["recommended_price"], Decimal("30.00"))
        below = recommend_price(regular_price="100", current_discounted_price="20", available_quantity=20, minutes_remaining=20)
        self.assertEqual(below["recommended_price"], Decimal("20.00"))
        self.assertIn("existing_price_below_policy_floor_preserved", below["constraints"])
        rounded = recommend_price(regular_price="10", current_discounted_price="9.99", available_quantity=1, minutes_remaining=60)
        self.assertEqual(rounded["recommended_price"], Decimal("8.99"))
        zero = recommend_price(regular_price="0", current_discounted_price="0", available_quantity=2, minutes_remaining=300)
        self.assertEqual(zero["recommended_price"], Decimal("0.00"))

    def test_invalid_money_quantity_sold_out_and_expired(self):
        for kwargs in (
            {"regular_price": -1, "current_discounted_price": 0},
            {"regular_price": "NaN", "current_discounted_price": 0},
            {"regular_price": 1, "current_discounted_price": 2},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(PricingInputError):
                recommend_price(**kwargs, available_quantity=1, minutes_remaining=30)
        for quantity in (-1, 1.5, True):
            with self.subTest(quantity=quantity), self.assertRaises(PricingInputError):
                recommend_price(regular_price=10, current_discounted_price=8, available_quantity=quantity, minutes_remaining=30)
        sold_out = recommend_price(regular_price=10, current_discounted_price=8, available_quantity=0, minutes_remaining=30)
        self.assertFalse(sold_out["available"])
        expired = recommend_price(regular_price=10, current_discounted_price=8, available_quantity=1, minutes_remaining=0)
        self.assertFalse(expired["available"])

    def test_forecast_policy_rejects_synthetic_stale_low_quality_and_mismatch(self):
        policy = PricingPolicy(forecast_adjustments_enabled=True)
        now = datetime(2026, 12, 5, tzinfo=timezone.utc)
        metadata = {"training_timestamp": "2026-12-01T00:00:00+00:00", "selected_metrics": {"mae": 1, "r2": .5}, "testing_sample_count": 100,
                    "dataset_source": "actual", "demonstration_only": False}
        forecast = {"restaurant_id": 4, "dataset_source": "actual", "demonstration_only": False,
                    "forecasts": [{"date": "2026-12-07", "predicted_booked_quantity": 10, "predicted_surplus_quantity": 20}]}
        okay = forecast_eligibility(metadata=metadata, forecast=forecast, restaurant_id=4, target_date="2026-12-07", now=now, policy=policy)
        self.assertTrue(okay["eligible"])
        self.assertLessEqual(okay["adjustment_percent"], 5)
        hybrid = recommend_price(regular_price=100, current_discounted_price=80, available_quantity=1,
            minutes_remaining=300, forecast_adjustment_percent=5,
            forecast_context={"eligible": True, "dataset_source": "actual", "demonstration_only": False}, policy=policy)
        self.assertEqual(hybrid["forecast_adjustment_percent"], 5)
        self.assertEqual(hybrid["recommended_price"], Decimal("76.00"))
        disabled = recommend_price(regular_price=100, current_discounted_price=80, available_quantity=1,
            minutes_remaining=300, forecast_adjustment_percent=5,
            forecast_context={"eligible": True, "dataset_source": "actual", "demonstration_only": False})
        self.assertEqual(disabled["forecast_adjustment_percent"], 0)
        synthetic = {**metadata, "dataset_source": "synthetic", "demonstration_only": True}
        self.assertFalse(forecast_eligibility(metadata=synthetic, forecast=forecast, restaurant_id=4, target_date="2026-12-07", now=now, policy=policy)["eligible"])
        self.assertFalse(forecast_eligibility(metadata=metadata, forecast=forecast, restaurant_id=5, target_date="2026-12-07", now=now, policy=policy)["eligible"])
        stale = {**metadata, "training_timestamp": "2026-10-01T00:00:00+00:00"}
        self.assertFalse(forecast_eligibility(metadata=stale, forecast=forecast, restaurant_id=4, target_date="2026-12-07", now=now, policy=policy)["eligible"])
        low = {**metadata, "selected_metrics": {"mae": 1, "r2": .1}}
        self.assertFalse(forecast_eligibility(metadata=low, forecast=forecast, restaurant_id=4, target_date="2026-12-07", now=now, policy=policy)["eligible"])
        high_demand = {**forecast, "forecasts": [{"date": "2026-12-07", "predicted_booked_quantity": 20, "predicted_surplus_quantity": 20}]}
        self.assertFalse(forecast_eligibility(metadata=metadata, forecast=high_demand, restaurant_id=4, target_date="2026-12-07", now=now, policy=policy)["eligible"])


if __name__ == "__main__":
    unittest.main()
