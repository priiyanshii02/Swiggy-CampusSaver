import unittest
from datetime import datetime, time, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.models import Booking, FoodListing, RestaurantProfile, User
from app.services.pickup_schedule import LOCAL_TZ


class PricingApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.partner = User(full_name="Partner", email="pricing-partner@test.example", hashed_password="hash", role="restaurant_partner")
        self.other = User(full_name="Other", email="pricing-other@test.example", hashed_password="hash", role="restaurant_partner")
        self.admin = User(full_name="Admin", email="pricing-admin@test.example", hashed_password="hash", role="admin")
        self.student = User(full_name="Student", email="pricing-student@test.example", hashed_password="hash", role="student")
        self.organizer = User(full_name="Organizer", email="pricing-organizer@test.example", hashed_password="hash", role="event_organizer")
        self.db.add_all([self.partner, self.other, self.admin, self.student, self.organizer])
        self.db.flush()
        self.restaurant = RestaurantProfile(owner_user_id=self.partner.id, restaurant_name="Cafe", address="Address", campus_location="North", contact_information="private", approval_status="approved")
        self.other_restaurant = RestaurantProfile(owner_user_id=self.other.id, restaurant_name="Other Cafe", address="Address", campus_location="South", contact_information="private", approval_status="approved")
        self.db.add_all([self.restaurant, self.other_restaurant])
        self.db.flush()
        self.listing = self._listing(self.restaurant.id, "published")
        self.other_listing = self._listing(self.other_restaurant.id, "published")
        self.paused_listing = self._listing(self.restaurant.id, "paused")
        self.db.add_all([self.listing, self.other_listing, self.paused_listing])
        self.db.flush()
        self.booking = Booking(student_id=self.student.id, listing_id=self.listing.id, quantity=1, unit_price=Decimal("8.00"), total_amount=Decimal("8.00"), status="completed")
        self.db.add(self.booking)
        self.db.commit()
        self.current = self.partner
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current
        self.client = TestClient(app)

    def _listing(self, restaurant_id, status):
        return FoodListing(restaurant_id=restaurant_id, food_name="Meal", description="Meal details", category="meals",
            available_quantity=5, regular_price=Decimal("10.00"), discounted_price=Decimal("8.00"),
            pickup_start_time=time(12, 0), pickup_end_time=time(13, 0), location="North",
            food_safety_information="Prepared today", status=status)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_partner_ownership_admin_access_and_other_roles(self):
        path = f"/ai/pricing/recommendation/{self.listing.id}"
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["available"])
        self.assertIn("pickup date is missing", response.json()["unavailable_reason"].lower())
        self.assertTrue(response.json()["advisory_only"])
        self.assertEqual(self.client.get(f"/ai/pricing/recommendation/{self.other_listing.id}").status_code, 404)
        self.assertEqual(self.client.get("/ai/pricing/recommendation/99999").status_code, 404)
        self.current = self.admin
        self.assertEqual(self.client.get(f"/ai/pricing/recommendation/{self.other_listing.id}").status_code, 200)
        for user in (self.student, self.organizer):
            self.current = user
            self.assertEqual(self.client.get(path).status_code, 403)

    def test_ineligible_status_and_booking_snapshot_are_unchanged(self):
        response = self.client.get(f"/ai/pricing/recommendation/{self.paused_listing.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("not eligible", response.json()["unavailable_reason"])
        self.db.refresh(self.booking)
        self.assertEqual(self.booking.unit_price, Decimal("8.00"))
        self.assertEqual(self.booking.total_amount, Decimal("8.00"))

    def test_unauthenticated_requests_are_rejected(self):
        app.dependency_overrides.pop(get_current_user)
        response = self.client.get(f"/ai/pricing/recommendation/{self.listing.id}")
        self.assertIn(response.status_code, (401, 403))

    def test_future_pickup_returns_real_recommendation_without_modifying_listing(self):
        deadline = datetime.now(LOCAL_TZ) + timedelta(minutes=20)
        listing = self._listing(self.restaurant.id, "published")
        listing.pickup_date = deadline.date()
        listing.pickup_start_time = time(0, 0)
        listing.pickup_end_time = deadline.time().replace(tzinfo=None)
        self.db.add(listing)
        self.db.commit()
        result = self.client.get(f"/ai/pricing/recommendation/{listing.id}")
        self.assertEqual(result.status_code, 200, result.text)
        payload = result.json()
        self.assertTrue(payload["available"])
        self.assertEqual(payload["recommended_discounted_price"], "6.40")
        self.assertEqual(payload["time_based_adjustment_percent"], 20)
        self.assertEqual(payload["pricing_strategy"], "rule_based")
        self.db.refresh(listing)
        self.assertEqual(listing.discounted_price, Decimal("8.00"))


if __name__ == "__main__":
    unittest.main()
