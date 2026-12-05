import unittest
from datetime import datetime, timezone
from decimal import Decimal

import pandas as pd

from app.ml.feature_engineering import DEMAND_FEATURES, SURPLUS_FEATURES, prepare_demand_dataset, prepare_surplus_dataset
from app.ml.preprocessing import clean_frame, preprocess_tables
from app.ml.data_loader import TABLE_COLUMNS


def empty_tables():
    return {name: pd.DataFrame(columns=cols) for name, cols in TABLE_COLUMNS.items()}


class MLPreprocessingTests(unittest.TestCase):
    def test_clean_frame_handles_decimal_null_duplicates_categories_and_bad_dates(self):
        raw = pd.DataFrame({"price": [Decimal("2.50"), Decimal("2.50"), "bad"], "kind": [" Meals ", " Meals ", None], "when": [datetime(2025, 1, 1, tzinfo=timezone.utc)] * 3})
        result = clean_frame(raw, numeric=("price",), dates=("when",), categories=("kind",))
        self.assertEqual(len(result), 2)
        self.assertEqual(result.iloc[0].kind, "meals")
        self.assertTrue(pd.isna(result.iloc[1].price))
        self.assertEqual(str(result.iloc[0].when.tz), "Asia/Kolkata")

    def test_invalid_prices_quantities_and_movements_are_removed(self):
        data = empty_tables()
        data["food_listings"] = pd.DataFrame([{"listing_id": 1, "regular_price": -2, "discounted_price": 1, "available_quantity": 3}])
        data["bookings"] = pd.DataFrame([{"booking_id": 1, "listing_id": 1, "quantity": 0, "unit_price": 2, "total_amount": 2}])
        data["inventory_movements"] = pd.DataFrame([{"movement_id": 1, "listing_id": 1, "movement_type": "manual_adjustment", "previous_quantity": 1, "new_quantity": 3, "quantity_change": -2}])
        clean = preprocess_tables(data)
        self.assertTrue(clean["food_listings"].empty)
        self.assertTrue(clean["bookings"].empty)
        self.assertTrue(clean["inventory_movements"].empty)

    def test_demand_target_counts_cancelled_and_no_show_but_never_exposes_outcome(self):
        data = empty_tables()
        stamp = datetime(2025, 1, 4, 19, tzinfo=timezone.utc)  # Saturday, local Sunday
        data["bookings"] = pd.DataFrame([
            {"booking_id": 1, "listing_id": 7, "quantity": 2, "unit_price": Decimal("5"), "total_amount": 10, "status": "cancelled", "booking_date": stamp},
            {"booking_id": 2, "listing_id": 7, "quantity": 3, "unit_price": Decimal("5"), "total_amount": 15, "status": "no_show", "booking_date": stamp},
        ])
        data["food_listings"] = pd.DataFrame([{"listing_id": 7, "restaurant_id": 4, "category": " MEALS "}])
        data["restaurants"] = pd.DataFrame([{"restaurant_id": 4, "campus_location": "North"}])
        result = prepare_demand_dataset(data)
        self.assertEqual(result.iloc[0].daily_booked_quantity, 5)
        self.assertTrue(result.iloc[0].is_weekend)
        self.assertNotIn("status", result.columns)
        self.assertNotIn("available_quantity", result.columns)
        self.assertNotIn("student_id", result.columns)

    def test_surplus_uses_initial_stock_target_not_current_quantity(self):
        data = empty_tables()
        data["inventory_movements"] = pd.DataFrame([{"movement_id": 1, "listing_id": 1, "movement_type": "initial_stock", "previous_quantity": 0, "new_quantity": 12, "quantity_change": 12, "created_at": datetime(2025, 1, 1, tzinfo=timezone.utc)}, {"movement_id": 2, "listing_id": 1, "movement_type": "manual_adjustment", "previous_quantity": 12, "new_quantity": 2, "quantity_change": -10}])
        data["food_listings"] = pd.DataFrame([{"listing_id": 1, "restaurant_id": 3, "category": "meals", "available_quantity": 2, "regular_price": 10, "discounted_price": 8, "status": "sold_out"}])
        data["restaurants"] = pd.DataFrame([{"restaurant_id": 3, "campus_location": "North"}])
        result = prepare_surplus_dataset(data)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0].initial_surplus_quantity, 12)
        self.assertNotIn("available_quantity", result.columns)
        self.assertNotIn("status", result.columns)
        self.assertNotIn("regular_price", SURPLUS_FEATURES)
        self.assertNotIn("discount_percentage", SURPLUS_FEATURES)
        self.assertNotIn("status", DEMAND_FEATURES)
        self.assertNotIn("booking_hour", DEMAND_FEATURES)

    def test_empty_targets_are_schemaful(self):
        self.assertEqual(len(prepare_demand_dataset(empty_tables())), 0)
        self.assertEqual(len(prepare_surplus_dataset(empty_tables())), 0)


if __name__ == "__main__":
    unittest.main()
