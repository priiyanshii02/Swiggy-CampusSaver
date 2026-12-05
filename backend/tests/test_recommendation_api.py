import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.models import Booking, FoodListing, InventoryMovement, RestaurantProfile, User
from app.services.pickup_schedule import LOCAL_TZ


class RecommendationApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.student = self._user("recommend-student@test.example", "student")
        self.other_student = self._user("recommend-other@test.example", "student")
        self.partner = self._user("recommend-partner@test.example", "restaurant_partner")
        self.south_partner = self._user("recommend-south-partner@test.example", "restaurant_partner")
        self.pending_partner = self._user("recommend-pending-partner@test.example", "restaurant_partner")
        self.organizer = self._user("recommend-organizer@test.example", "event_organizer")
        self.admin = self._user("recommend-admin@test.example", "admin")
        self.restaurant = self._restaurant(self.partner, "Campus Cafe", "North Campus", "approved")
        self.south_restaurant = self._restaurant(self.south_partner, "South Cafe", "South Campus", "approved", suffix="south")
        self.pending_restaurant = self._restaurant(self.pending_partner, "Pending Cafe", "North Campus", "pending", suffix="pending")
        future_date = datetime.now(LOCAL_TZ).date() + timedelta(days=2)
        self.history_listing = self._listing(self.restaurant, "Spicy vegetable biryani", "Basmati rice with spices", "meals", 0, "removed", datetime.now(LOCAL_TZ).date() - timedelta(days=2))
        self.best_listing = self._listing(self.restaurant, "Vegetable biryani", "Spiced rice bowl", "meals", 5, "published", future_date, regular="100", discounted="70")
        self.other_listing = self._listing(self.south_restaurant, "Lemon iced tea", "Cold citrus drink", "beverages", 4, "published", future_date, regular="10", discounted="9")
        self.pending_listing = self._listing(self.pending_restaurant, "Pending food", "Meal", "meals", 3, "published", future_date)
        self.expired_listing = self._listing(self.restaurant, "Old food", "Old meal", "meals", 3, "published", datetime.now(LOCAL_TZ).date() - timedelta(days=1))
        self.undated_listing = self._listing(self.restaurant, "Undated food", "Unknown schedule", "meals", 3, "published", None)
        self.soldout_listing = self._listing(self.restaurant, "Sold out food", "Meal", "meals", 0, "sold_out", future_date)
        self.booking = Booking(student_id=self.student.id, listing_id=self.history_listing.id, quantity=1,
            unit_price=Decimal("12.50"), total_amount=Decimal("12.50"), status="completed")
        self.other_booking = Booking(student_id=self.other_student.id, listing_id=self.other_listing.id, quantity=1,
            unit_price=Decimal("9.00"), total_amount=Decimal("9.00"), status="completed")
        self.db.add_all([self.booking, self.other_booking])
        self.db.commit()
        self.current = self.student
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current
        self.client = TestClient(app)

    def _user(self, email, role):
        user = User(full_name=email.split("@")[0], email=email, hashed_password="hash", role=role)
        self.db.add(user)
        self.db.flush()
        return user

    def _restaurant(self, owner, name, campus, approval, suffix="main"):
        restaurant = RestaurantProfile(owner_user_id=owner.id, restaurant_name=f"{name} {suffix}", address="Address",
            campus_location=campus, contact_information="private", approval_status=approval)
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def _listing(self, restaurant, name, description, category, quantity, status, pickup_date,
                 regular="20", discounted="10"):
        listing = FoodListing(restaurant_id=restaurant.id, food_name=name, description=description,
            category=category, available_quantity=quantity, regular_price=Decimal(regular),
            discounted_price=Decimal(discounted), pickup_date=pickup_date,
            pickup_start_time=time(10, 0), pickup_end_time=time(20, 0), location="Counter",
            food_safety_information="Stored safely", status=status)
        self.db.add(listing)
        self.db.flush()
        return listing

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_personalized_ranking_and_explicit_filters(self):
        before_bookings = self.db.query(Booking).count()
        before_movements = self.db.query(InventoryMovement).count()
        response = self.client.get("/ai/recommendations/student")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["strategy"], "cold_start")
        self.assertFalse(payload["sufficient_booking_history"])
        ids = [item["listing_id"] for item in payload["recommendations"]]
        self.assertIn(self.best_listing.id, ids)
        self.assertNotIn(self.expired_listing.id, ids)
        self.assertNotIn(self.undated_listing.id, ids)
        self.assertNotIn(self.pending_listing.id, ids)
        self.assertNotIn(self.soldout_listing.id, ids)
        filtered = self.client.get("/ai/recommendations/student", params={
            "campus_location": "North", "category": "meals", "max_price": "80",
            "pickup_date": str(self.best_listing.pickup_date), "restaurant_id": self.restaurant.id,
        })
        self.assertEqual(filtered.status_code, 200, filtered.text)
        self.assertEqual([r["listing_id"] for r in filtered.json()["recommendations"]], [self.best_listing.id])
        self.assertIn("Within your selected maximum budget.", filtered.json()["recommendations"][0]["recommendation_reasons"])
        self.assertEqual(self.db.query(Booking).count(), before_bookings)
        self.assertEqual(self.db.query(InventoryMovement).count(), before_movements)
        self.db.refresh(self.best_listing)
        self.assertEqual(self.best_listing.discounted_price, Decimal("70.00"))

    def test_personalization_uses_only_authenticated_student_history(self):
        completed = Booking(student_id=self.student.id, listing_id=self.history_listing.id, quantity=1,
            unit_price=Decimal("12.50"), total_amount=Decimal("12.50"), status="completed")
        self.db.add(completed)
        self.db.commit()
        own = self.client.get("/ai/recommendations/student", params={"student_id": self.other_student.id})
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.json()["strategy"], "personalized")
        self.assertTrue(own.json()["sufficient_booking_history"])
        self.assertTrue(any("completed booking history" in reason for item in own.json()["recommendations"] for reason in item["recommendation_reasons"]))
        self.current = self.other_student
        other = self.client.get("/ai/recommendations/student")
        self.assertEqual(other.json()["strategy"], "cold_start")

    def test_cold_start_pagination_empty_results_and_invalid_filters(self):
        first = self.client.get("/ai/recommendations/student", params={"limit": 1, "offset": 0}).json()
        second = self.client.get("/ai/recommendations/student", params={"limit": 1, "offset": 1}).json()
        self.assertEqual(first["returned"], 1)
        self.assertEqual(second["returned"], 1)
        self.assertNotEqual(first["recommendations"][0]["listing_id"], second["recommendations"][0]["listing_id"])
        self.assertEqual(self.client.get("/ai/recommendations/student", params={"category": "not-a-category"}).status_code, 422)
        self.assertEqual(self.client.get("/ai/recommendations/student", params={"min_price": 20, "max_price": 10}).status_code, 422)
        self.assertEqual(self.client.get("/ai/recommendations/student", params={"restaurant_id": 99999}).json()["recommendations"], [])
        self.assertEqual(self.client.get("/ai/recommendations/student", params={"pickup_date": "2020-01-01"}).status_code, 422)
        self.assertEqual(self.client.get("/ai/recommendations/student", params={"limit": 100}).status_code, 422)

    def test_non_student_and_unauthenticated_users_are_rejected(self):
        for user in (self.partner, self.organizer, self.admin):
            self.current = user
            self.assertEqual(self.client.get("/ai/recommendations/student").status_code, 403)
        self.current = self.student
        app.dependency_overrides.pop(get_current_user)
        response = self.client.get("/ai/recommendations/student")
        self.assertIn(response.status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
