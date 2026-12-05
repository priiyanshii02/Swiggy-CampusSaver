import unittest
from datetime import datetime, time, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.ml.data_loader import extract_ml_data
from app.models import Booking, FoodListing, InventoryMovement, RestaurantProfile, User


class MLDataLoaderTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_extracts_curated_records_without_personal_data(self):
        user = User(full_name="Student", email="private@example.test", hashed_password="secret", role="student")
        owner = User(full_name="Owner", email="owner@example.test", hashed_password="secret", role="restaurant_partner")
        self.session.add_all([user, owner])
        self.session.flush()
        restaurant = RestaurantProfile(owner_user_id=owner.id, restaurant_name="Cafe", address="A", campus_location="North", contact_information="private contact", approval_status="approved")
        self.session.add(restaurant)
        self.session.flush()
        listing = FoodListing(restaurant_id=restaurant.id, food_name="Meal", category="Meals", available_quantity=8, regular_price=Decimal("10"), discounted_price=Decimal("8"), pickup_start_time=time(12), pickup_end_time=time(13), location="North", status="published")
        self.session.add(listing)
        self.session.flush()
        booking = Booking(student_id=user.id, listing_id=listing.id, quantity=2, unit_price=Decimal("8"), total_amount=Decimal("16"), status="cancelled", booking_date=datetime(2025, 1, 1, tzinfo=timezone.utc))
        self.session.add(booking)
        self.session.flush()
        self.session.add(InventoryMovement(listing_id=listing.id, movement_type="initial_stock", quantity_change=10, previous_quantity=0, new_quantity=10, reason="Opening stock", created_at=datetime(2025, 1, 1, tzinfo=timezone.utc)))
        self.session.commit()

        result = extract_ml_data(self.session)
        self.assertEqual(len(result["food_listings"]), 1)
        self.assertEqual(result["bookings"].iloc[0].quantity, 2)
        self.assertNotIn("student_id", result["bookings"].columns)
        self.assertNotIn("contact_information", result["restaurants"].columns)

    def test_empty_database_returns_empty_schemaful_frames(self):
        result = extract_ml_data(self.session)
        self.assertEqual(len(result), 5)
        self.assertEqual(len(result["bookings"]), 0)
        self.assertIn("booking_date", result["bookings"].columns)


if __name__ == "__main__":
    unittest.main()
