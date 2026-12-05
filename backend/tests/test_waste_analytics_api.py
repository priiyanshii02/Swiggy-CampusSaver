import unittest
from datetime import date, time, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.models import FoodListing, RestaurantProfile, User
from app.models.booking import Booking
from app.models.inventory_movement import InventoryMovement


class WasteAnalyticsApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.admin = self._user("admin@waste-api.test", "admin")
        self.owner = self._user("owner@waste-api.test", "restaurant_partner")
        self.other_owner = self._user("other@waste-api.test", "restaurant_partner")
        self.student = self._user("student@waste-api.test", "student")
        self.organizer = self._user("organizer@waste-api.test", "event_organizer")
        self.restaurant = self._restaurant(self.owner, "Cafe")
        self.other_restaurant = self._restaurant(self.other_owner, "Other Cafe")
        self.db.commit()
        self.current = self.admin
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _user(self, email, role):
        user = User(full_name=email, email=email, hashed_password="hash", role=role)
        self.db.add(user)
        self.db.flush()
        return user

    def _restaurant(self, owner, name):
        restaurant = RestaurantProfile(owner_user_id=owner.id, restaurant_name=name,
            address="Address", campus_location="North", contact_information="private", approval_status="approved")
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def test_role_and_restaurant_ownership_boundaries(self):
        start = (date.today() - timedelta(days=2)).isoformat()
        end = date.today().isoformat()
        self.assertEqual(self.client.get(f"/ai/analytics/waste/summary?start_date={start}&end_date={end}").status_code, 200)
        self.assertEqual(self.client.get(f"/ai/analytics/waste/restaurants/{self.restaurant.id}").status_code, 200)
        self.assertEqual(self.client.get(f"/ai/analytics/waste/trends?group_by=monthly").status_code, 200)
        self.assertEqual(self.client.get(f"/ai/analytics/waste/restaurants/{self.restaurant.id}/trends").status_code, 200)
        self.current = self.owner
        self.assertEqual(self.client.get(f"/ai/analytics/waste/restaurants/{self.restaurant.id}").status_code, 200)
        self.assertEqual(self.client.get(f"/ai/analytics/waste/restaurants/{self.other_restaurant.id}").status_code, 404)
        self.assertEqual(self.client.get("/ai/analytics/waste/summary").status_code, 403)
        self.assertEqual(self.client.get("/ai/analytics/waste/trends").status_code, 403)
        for user in (self.student, self.organizer):
            self.current = user
            self.assertEqual(self.client.get(f"/ai/analytics/waste/restaurants/{self.restaurant.id}").status_code, 403)
        self.current = self.admin
        self.assertEqual(self.client.get(f"/ai/analytics/waste/restaurants/{self.other_restaurant.id}").status_code, 200)

    def test_validation_empty_response_and_read_only_behavior(self):
        before = (self.db.query(FoodListing).count(), self.db.query(Booking).count(), self.db.query(InventoryMovement).count())
        self.assertEqual(self.client.get("/ai/analytics/waste/summary?start_date=2026-12-06&end_date=2026-12-05").status_code, 422)
        self.assertEqual(self.client.get("/ai/analytics/waste/summary?group_by=yearly").status_code, 422)
        self.assertEqual(self.client.get("/ai/analytics/waste/summary?start_date=2024-01-01&end_date=2026-12-05").status_code, 422)
        response = self.client.get("/ai/analytics/waste/summary")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["metrics"]["total_food_listings"], 0)
        self.assertIsNone(response.json()["metrics"]["food_rescue_rate"])
        after = (self.db.query(FoodListing).count(), self.db.query(Booking).count(), self.db.query(InventoryMovement).count())
        self.assertEqual(before, after)

    def test_unauthenticated_requests_are_rejected(self):
        app.dependency_overrides.pop(get_current_user)
        response = self.client.get("/ai/analytics/waste/summary")
        self.assertIn(response.status_code, (401, 403))

    def test_populated_summary_response_schema_and_cohort_values(self):
        today = date.today()
        listing = FoodListing(restaurant_id=self.restaurant.id, food_name="Meal", description="Meal",
            category="meals", available_quantity=3, regular_price=Decimal("10"), discounted_price=Decimal("6"),
            pickup_date=today, pickup_start_time=time(10), pickup_end_time=time(14), location="North",
            food_safety_information="Prepared", status="published")
        self.db.add(listing)
        self.db.flush()
        movement = InventoryMovement(listing_id=listing.id, movement_type="initial_stock",
            quantity_change=5, previous_quantity=0, new_quantity=5, reason="Initial listed stock")
        self.db.add(movement)
        booking = Booking(student_id=self.student.id, listing_id=listing.id, quantity=2,
            unit_price=Decimal("6"), total_amount=Decimal("12"), status="completed")
        self.db.add(booking)
        self.db.flush()
        self.db.add(InventoryMovement(listing_id=listing.id, booking_id=booking.id,
            movement_type="booking_reserved", quantity_change=-2, previous_quantity=5,
            new_quantity=3, reason="Booking reservation"))
        self.db.commit()
        response = self.client.get(f"/ai/analytics/waste/restaurants/{self.restaurant.id}?start_date={today}&end_date={today}")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["metrics"]["documented_supply_units"], 5)
        self.assertEqual(payload["metrics"]["collected_quantity_units"], 2)
        self.assertEqual(payload["metrics"]["food_rescue_rate"], 0.4)
        self.assertEqual(payload["metrics"]["completed_booking_value"], "12.00")
        trend = self.client.get(f"/ai/analytics/waste/trends?start_date={today}&end_date={today}&group_by=daily")
        self.assertEqual(trend.status_code, 200, trend.text)
        self.assertTrue(trend.json()["data_quality"]["completion_timestamp_available"] is False)
        self.assertEqual(trend.json()["trends"][0]["pickup_cohort_collected_quantity_units_current_status"], 2)


if __name__ == "__main__":
    unittest.main()
