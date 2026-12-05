import unittest
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.connection import Base
from app.models.booking import Booking
from app.models.inventory_movement import InventoryMovement
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.services.analytics_dates import analytics_date_range, local_period
from app.services.pickup_schedule import LOCAL_TZ
from app.services.waste_analytics_service import (
    get_platform_waste_analytics, get_restaurant_waste_analytics, get_waste_trends,
)


class WasteAnalyticsServiceTests(unittest.TestCase):
    NOW = datetime(2026, 12, 5, 12, 0, tzinfo=LOCAL_TZ)

    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.partner = self._user("partner@waste.test", "restaurant_partner")
        self.student = self._user("student@waste.test", "student")
        self.restaurant = RestaurantProfile(owner_user_id=self.partner.id, restaurant_name="Cafe", address="Addr", campus_location="North", contact_information="private", approval_status="approved")
        self.db.add(self.restaurant)
        self.db.flush()
        self.listing = self._listing("Past meal", date(2026, 12, 4), 8)
        self.future_listing = self._listing("Future meal", date(2026, 12, 7), 5)
        self.legacy_listing = self._listing("Undated meal", None, 2)
        self.db.commit()
        self._create_bookings_and_movements()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _user(self, email, role):
        user = User(full_name=email.split("@")[0], email=email, hashed_password="hash", role=role)
        self.db.add(user)
        self.db.flush()
        return user

    def _listing(self, name, pickup_date, stock):
        item = FoodListing(restaurant_id=self.restaurant.id, food_name=name, description="Meal", category="meals",
            available_quantity=stock, regular_price=Decimal("10"), discounted_price=Decimal("6"),
            pickup_date=pickup_date, pickup_start_time=time(10), pickup_end_time=time(14),
            location="North", food_safety_information="Prepared", status="published",
            created_at=self.NOW.astimezone(timezone.utc))
        self.db.add(item)
        self.db.flush()
        return item

    def _movement(self, listing, movement_type, previous, new, day=4, booking_id=None):
        timestamp = datetime(2026, 12, day, 8, tzinfo=timezone.utc)
        self.db.add(InventoryMovement(listing_id=listing.id, booking_id=booking_id,
            movement_type=movement_type, quantity_change=new - previous,
            previous_quantity=previous, new_quantity=new, reason="Recorded operational movement",
            created_at=timestamp))

    def _create_bookings_and_movements(self):
        # Supply chain: initial 10 + 5 added - 2 adjusted, then completed, cancelled,
        # no-show and active reservation movements reconcile exactly to current stock 8.
        self.listing.available_quantity = 8
        records = [
            ("completed", 2, Decimal("12.00")),
            ("cancelled", 3, Decimal("18.00")),
            ("no_show", 1, Decimal("6.00")),
            ("pending", 2, Decimal("12.00")),
        ]
        bookings = []
        for status, quantity, amount in records:
            booking = Booking(student_id=self.student.id, listing_id=self.listing.id,
                quantity=quantity, unit_price=Decimal("6.00"), total_amount=amount,
                status=status, booking_date=datetime(2026, 12, 4, 9, tzinfo=timezone.utc))
            self.db.add(booking)
            bookings.append(booking)
        self.db.flush()
        state = 0
        self._movement(self.listing, "initial_stock", state, 10)
        state = 10
        self._movement(self.listing, "manual_adjustment", state, 15)
        state = 15
        self._movement(self.listing, "manual_adjustment", state, 13)
        state = 13
        for booking in bookings:
            self._movement(self.listing, "booking_reserved", state, state - booking.quantity, booking_id=booking.id)
            state -= booking.quantity
            if booking.status == "cancelled":
                self._movement(self.listing, "booking_cancelled", state, state + booking.quantity, booking_id=booking.id)
                state += booking.quantity
        self._movement(self.future_listing, "initial_stock", 0, 5)
        self.db.commit()

    def test_supply_bookings_waste_finance_and_rescue_are_separate(self):
        before = (self.listing.available_quantity, self.db.query(Booking).count(), self.db.query(InventoryMovement).count())
        result = get_restaurant_waste_analytics(self.db, self.restaurant.id,
            start_date=date(2026, 12, 4), end_date=date(2026, 12, 8), now=self.NOW)
        metrics = result["metrics"]
        self.assertEqual(metrics["initial_stock_units"], 15)
        self.assertEqual(metrics["additional_supply_units"], 5)
        self.assertEqual(metrics["negative_manual_adjustment_units"], 2)
        self.assertEqual(metrics["net_adjusted_supply_units"], 18)
        self.assertEqual(metrics["documented_supply_units"], 18)
        self.assertEqual(metrics["collected_quantity_units"], 2)
        self.assertAlmostEqual(metrics["food_rescue_rate"], 2 / 18, places=6)
        self.assertEqual(metrics["total_booking_count"], 4)
        self.assertEqual(metrics["active_reserved_quantity_units"], 2)
        self.assertEqual(metrics["cancelled_booking_count"], 1)
        self.assertEqual(metrics["no_show_booking_count"], 1)
        self.assertEqual(metrics["uncollected_available_stock_units"], 8)
        self.assertEqual(metrics["unresolved_expired_reservation_units"], 2)
        self.assertEqual(metrics["expired_no_show_booking_units"], 1)
        self.assertIsNone(metrics["combined_potential_waste_units"])
        self.assertEqual(metrics["completed_booking_value"], Decimal("12.00"))
        self.assertEqual(metrics["student_expenditure_on_completed_bookings"], Decimal("12.00"))
        self.assertIsNone(metrics["verified_historical_student_savings"])
        self.assertEqual(metrics["expired_listing_count"], 1)
        self.assertEqual(metrics["future_or_active_listing_count"], 1)
        self.assertEqual(result["data_quality"]["missing_pickup_date_listing_count_created_in_range"], 1)
        self.assertEqual(result["data_quality"]["inconsistent_inventory_listing_count"], 0)
        after = (self.listing.available_quantity, self.db.query(Booking).count(), self.db.query(InventoryMovement).count())
        self.assertEqual(before, after)
        self.assertFalse(result["data_quality"]["synthetic_data_used"])

    def test_duplicate_initial_is_counted_once_and_supply_becomes_unreliable(self):
        self._movement(self.listing, "initial_stock", 0, 10)
        self.db.commit()
        result = get_restaurant_waste_analytics(self.db, self.restaurant.id,
            start_date=date(2026, 12, 4), end_date=date(2026, 12, 8), now=self.NOW)
        metrics = result["metrics"]
        self.assertEqual(metrics["initial_stock_units"], 15)
        self.assertIsNone(metrics["documented_supply_units"])
        self.assertIsNone(metrics["food_rescue_rate"])
        self.assertEqual(result["data_quality"]["duplicate_initial_stock_movement_listing_count"], 1)
        trend = get_waste_trends(self.db, start_date=date(2026, 12, 4), end_date=date(2026, 12, 4),
            group_by="daily", restaurant_id=self.restaurant.id, now=self.NOW)["trends"][0]
        self.assertEqual(trend["supplied_quantity_units"], 20)

    def test_incomplete_and_zero_denominator_are_unknown_not_zero_rate(self):
        self.db.query(InventoryMovement).delete()
        self.db.commit()
        result = get_restaurant_waste_analytics(self.db, self.restaurant.id,
            start_date=date(2026, 12, 4), end_date=date(2026, 12, 8), now=self.NOW)
        self.assertIsNone(result["metrics"]["food_rescue_rate"])
        self.assertEqual(result["metrics"]["food_rescue_rate_status"], "unavailable_incomplete_supply")
        self.assertEqual(result["data_quality"]["missing_initial_stock_movement_listing_count"], 2)

    def test_rescue_rate_above_supply_is_reported_and_flagged_without_clamping(self):
        other_owner = self._user("other-partner@waste.test", "restaurant_partner")
        other_restaurant = RestaurantProfile(owner_user_id=other_owner.id, restaurant_name="Other", address="Addr",
            campus_location="South", contact_information="private", approval_status="approved")
        self.db.add(other_restaurant)
        self.db.flush()
        listing = self._listing("Bad reconciliation", date(2026, 12, 4), 10)
        listing.restaurant_id = other_restaurant.id
        booking = Booking(student_id=self.student.id, listing_id=listing.id, quantity=11,
            unit_price=Decimal("1"), total_amount=Decimal("11"), status="completed",
            booking_date=datetime(2026, 12, 4, 9, tzinfo=timezone.utc))
        self.db.add(booking)
        self.db.flush()
        self._movement(listing, "initial_stock", 0, 10)
        self.db.commit()
        result = get_restaurant_waste_analytics(self.db, other_restaurant.id,
            start_date=date(2026, 12, 4), end_date=date(2026, 12, 4), now=self.NOW)
        self.assertEqual(result["metrics"]["food_rescue_rate"], 1.1)
        self.assertTrue(result["metrics"]["rescue_rate_reconciliation_problem"])
        self.assertEqual(result["metrics"]["food_rescue_rate_status"], "inconsistent_collected_exceeds_supply")

    def test_platform_aggregates_and_trends(self):
        result = get_platform_waste_analytics(self.db, start_date=date(2026, 12, 4),
            end_date=date(2026, 12, 8), group_by="daily", now=self.NOW)
        self.assertEqual(result["metrics"]["total_participating_restaurants"], 1)
        self.assertEqual(result["metrics"]["restaurants_with_food_rescue_activity"], 1)
        self.assertEqual(result["restaurant_breakdown"][0]["collected_quantity_units"], 2)
        self.assertEqual(result["category_breakdown"][0]["category"], "meals")
        self.assertTrue(result["trends"])
        self.assertEqual(result["trends"][0]["period_start"], date(2026, 12, 4))
        self.assertIn("pickup_cohort_food_rescue_rate", result["trends"][0])
        self.assertEqual(get_waste_trends(self.db, start_date=date(2026, 12, 1), end_date=date(2026, 12, 31),
            group_by="weekly", restaurant_id=self.restaurant.id, now=self.NOW)["trends"][0]["period_start"], date(2026, 11, 30))

    def test_empty_database_and_groupings_and_date_validation(self):
        self.db.query(InventoryMovement).delete()
        self.db.query(Booking).delete()
        self.db.query(FoodListing).delete()
        self.db.commit()
        empty = get_platform_waste_analytics(self.db, start_date=date(2026, 12, 4),
            end_date=date(2026, 12, 8), now=self.NOW)
        self.assertEqual(empty["metrics"]["total_food_listings"], 0)
        self.assertIsNone(empty["metrics"]["food_rescue_rate"])
        for grouping, expected in (("daily", date(2026, 12, 4)), ("weekly", date(2026, 11, 30)), ("monthly", date(2026, 12, 1))):
            self.assertEqual(local_period(datetime(2026, 12, 4, 10, tzinfo=LOCAL_TZ), grouping), expected)
        with self.assertRaises(ValueError):
            analytics_date_range(date(2026, 12, 6), date(2026, 12, 5), now=self.NOW)
        with self.assertRaises(ValueError):
            analytics_date_range(date(2025, 1, 1), date(2026, 12, 5), now=self.NOW)
        start, end, begin, finish = analytics_date_range(date(2026, 12, 5), date(2026, 12, 5), now=self.NOW)
        self.assertEqual((start, end), (date(2026, 12, 5), date(2026, 12, 5)))
        self.assertEqual(begin.astimezone(LOCAL_TZ).date(), date(2026, 12, 5))
        self.assertEqual(finish.astimezone(LOCAL_TZ).date(), date(2026, 12, 6))
        self.assertEqual(begin, datetime(2026, 12, 4, 18, 30, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
