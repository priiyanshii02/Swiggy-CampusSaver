import unittest
from datetime import time
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import configure_mappers

from app.database.connection import Base
from app.models import (
    AdminAuditLog,
    Booking,
    CampusEvent,
    EventOrder,
    FoodListing,
    InventoryMovement,
    IssueReport,
    QuotationRequest,
    RestaurantProfile,
    RestaurantQuotation,
    User,
)
from app.schemas.campus import BookingCreate, FoodListingCreate


class CampusSaverModelTests(unittest.TestCase):
    def test_metadata_creates_all_related_tables(self):
        engine = create_engine("sqlite:///:memory:")
        try:
            Base.metadata.create_all(engine)
            self.assertEqual(
                set(Base.metadata.tables),
                {
                    "users",
                    "restaurant_profiles",
                    "food_listings",
                    "bookings",
                    "inventory_movements",
                    "campus_events",
                    "restaurant_quotations",
                    "quotation_requests",
                    "event_orders",
                    "issue_reports",
                    "admin_audit_logs",
                },
            )
        finally:
            engine.dispose()

    def test_domain_models_are_registered(self):
        configure_mappers()
        self.assertEqual(User.__tablename__, "users")
        self.assertEqual(RestaurantProfile.__tablename__, "restaurant_profiles")
        self.assertEqual(FoodListing.__tablename__, "food_listings")
        self.assertEqual(Booking.__tablename__, "bookings")
        self.assertEqual(
            InventoryMovement.__tablename__,
            "inventory_movements",
        )
        self.assertEqual(CampusEvent.__tablename__, "campus_events")
        self.assertEqual(
            RestaurantQuotation.__tablename__,
            "restaurant_quotations",
        )
        self.assertEqual(QuotationRequest.__tablename__, "quotation_requests")
        self.assertEqual(EventOrder.__tablename__, "event_orders")
        self.assertEqual(IssueReport.__tablename__, "issue_reports")
        self.assertEqual(AdminAuditLog.__tablename__, "admin_audit_logs")

    def test_invalid_quantity_is_rejected(self):
        with self.assertRaises(ValidationError):
            BookingCreate(listing_id=1, quantity=0)
        with self.assertRaises(ValidationError):
            BookingCreate(listing_id=1, quantity=-1)

    def test_database_rejects_nonpositive_booking_quantity(self):
        engine = create_engine("sqlite:///:memory:")
        try:
            Base.metadata.create_all(engine)
            with engine.connect() as connection:
                with self.assertRaises(IntegrityError):
                    connection.execute(
                        Booking.__table__.insert().values(
                            student_id=1,
                            listing_id=1,
                            quantity=0,
                            unit_price=Decimal("4.00"),
                            total_amount=Decimal("0.00"),
                            status="pending",
                        )
                    )
        finally:
            engine.dispose()

    def test_database_rejects_negative_booking_unit_price(self):
        engine = create_engine("sqlite:///:memory:")
        try:
            Base.metadata.create_all(engine)
            with engine.connect() as connection:
                with self.assertRaises(IntegrityError):
                    connection.execute(
                        Booking.__table__.insert().values(
                            student_id=1,
                            listing_id=1,
                            quantity=1,
                            unit_price=Decimal("-1.00"),
                            total_amount=Decimal("0.00"),
                            status="pending",
                        )
                    )
        finally:
            engine.dispose()

    def test_database_rejects_negative_listing_price(self):
        engine = create_engine("sqlite:///:memory:")
        try:
            Base.metadata.create_all(engine)
            with engine.connect() as connection:
                with self.assertRaises(IntegrityError):
                    connection.execute(
                        FoodListing.__table__.insert().values(
                            restaurant_id=1,
                            food_name="Meal",
                            category="meal",
                            available_quantity=1,
                            regular_price=Decimal("-1.00"),
                            discounted_price=Decimal("0.00"),
                            pickup_start_time=time(12, 0),
                            pickup_end_time=time(13, 0),
                            location="Campus",
                            status="available",
                        )
                    )
        finally:
            engine.dispose()

    def test_invalid_listing_prices_and_pickup_window_are_rejected(self):
        values = {
            "food_name": "Meal",
            "description": "Fresh meal",
            "category": "meals",
            "available_quantity": 2,
            "regular_price": Decimal("10.00"),
            "discounted_price": Decimal("11.00"),
            "pickup_start_time": time(12, 0),
            "pickup_end_time": time(13, 0),
            "location": "Campus",
        }
        with self.assertRaises(ValidationError):
            FoodListingCreate(**values)

        values["discounted_price"] = Decimal("8.00")
        values["pickup_end_time"] = time(11, 0)
        with self.assertRaises(ValidationError):
            FoodListingCreate(**values)


if __name__ == "__main__":
    unittest.main()
