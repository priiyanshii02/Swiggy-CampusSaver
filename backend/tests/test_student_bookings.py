import os
import tempfile
import threading
import unittest
from datetime import date, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import Base
from app.models.booking import Booking
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.routers.student_bookings import (
    cancel_student_booking,
    create_student_booking,
    get_student_booking,
    get_student_bookings,
)
from app.schemas.campus import BookingCreate


class StudentBookingRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.student = self._create_user("student@example.com", "student")
        self.partner = self._create_user(
            "partner@example.com",
            "restaurant_partner",
        )
        self.other_student = self._create_user(
            "other-student@example.com",
            "student",
        )
        self.restaurant = self._create_restaurant(self.partner)
        self.listing = self._create_listing(self.restaurant, quantity=5)
        self.paused_listing = self._create_listing(
            self.restaurant,
            quantity=5,
            status="paused",
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _create_user(self, email, role):
        user = User(
            full_name=email.split("@")[0],
            email=email,
            hashed_password="test-hash",
            role=role,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def _create_restaurant(self, owner):
        restaurant = RestaurantProfile(
            owner_user_id=owner.id,
            restaurant_name="Campus Cafe",
            address="North Hall",
            campus_location="North Campus",
            contact_information="555-0100",
        )
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def _create_listing(self, restaurant, quantity, status="published", pickup_date=None, pickup_end=time(14, 0)):
        listing = FoodListing(
            restaurant_id=restaurant.id,
            food_name="Fresh wrap",
            description="A fresh meal",
            category="meals",
            available_quantity=quantity,
            regular_price=Decimal("10.00"),
            discounted_price=Decimal("6.25"),
            pickup_start_time=time(11, 0),
            pickup_end_time=pickup_end,
            pickup_date=pickup_date,
            location="North Hall counter",
            food_safety_information="Contains dairy",
            status=status,
        )
        self.db.add(listing)
        self.db.flush()
        return listing

    def _make_booking(self, quantity, listing_id=None):
        return create_student_booking(
            BookingCreate(
                listing_id=listing_id or self.listing.id,
                quantity=quantity,
                pickup_information="Call on arrival",
            ),
            current_user=self.student,
            db=self.db,
        )

    def test_booking_reserves_multiple_items_and_snapshots_discount_price(self):
        booking = self._make_booking(3)

        self.assertEqual(booking.quantity, 3)
        self.assertEqual(booking.unit_price, Decimal("6.25"))
        self.assertEqual(booking.total_amount, Decimal("18.75"))
        self.assertEqual(booking.status, "pending")
        self.assertEqual(
            self.db.query(FoodListing)
            .filter_by(id=self.listing.id)
            .one()
            .available_quantity,
            2,
        )

        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        listing.discounted_price = Decimal("2.00")
        self.db.commit()
        historical_booking = get_student_booking(
            booking.id,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual(historical_booking.unit_price, Decimal("6.25"))
        self.assertEqual(historical_booking.total_amount, Decimal("18.75"))

    def test_insufficient_stock_zero_and_negative_quantities_do_not_reserve(self):
        with self.assertRaises(HTTPException) as insufficient:
            self._make_booking(6)
        self.assertEqual(insufficient.exception.status_code, 409)

        for quantity in (0, -1):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValidationError):
                    BookingCreate(
                        listing_id=self.listing.id,
                        quantity=quantity,
                    )

        remaining = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        self.assertEqual(remaining.available_quantity, 5)
        self.assertEqual(self.db.query(Booking).count(), 0)

    def test_invalid_missing_and_paused_listings_are_rejected(self):
        with self.assertRaises(HTTPException) as missing:
            self._make_booking(1, listing_id=999)
        self.assertEqual(missing.exception.status_code, 404)

        with self.assertRaises(HTTPException) as paused:
            self._make_booking(1, listing_id=self.paused_listing.id)
        self.assertEqual(paused.exception.status_code, 409)

        stock = self.db.query(FoodListing).filter_by(
            id=self.paused_listing.id
        ).one().available_quantity
        self.assertEqual(stock, 5)

    def test_expired_pickup_listing_cannot_be_booked(self):
        expired = self._create_listing(self.restaurant, quantity=3, pickup_date=date.today() - timedelta(days=1))
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            self._make_booking(1, listing_id=expired.id)
        self.assertEqual(error.exception.status_code, 409)
        self.assertIn("pickup window has expired", error.exception.detail)
        self.assertEqual(self.db.query(Booking).count(), 0)

    def test_cancellation_restores_stock_once_and_is_student_scoped(self):
        booking = self._make_booking(2)
        self.db.expire_all()
        stock_after_booking = self.db.query(FoodListing).filter_by(
            id=self.listing.id
        ).one().available_quantity
        self.assertEqual(stock_after_booking, 3)

        with self.assertRaises(HTTPException) as wrong_student:
            get_student_booking(
                booking.id,
                current_user=self.other_student,
                db=self.db,
            )
        self.assertEqual(wrong_student.exception.status_code, 404)

        cancelled = cancel_student_booking(
            booking.id,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual(cancelled.status, "cancelled")
        self.db.expire_all()
        self.assertEqual(
            self.db.query(FoodListing).filter_by(id=self.listing.id).one()
            .available_quantity,
            5,
        )

        with self.assertRaises(HTTPException) as repeated:
            cancel_student_booking(
                booking.id,
                current_user=self.student,
                db=self.db,
            )
        self.assertEqual(repeated.exception.status_code, 409)
        self.db.expire_all()
        self.assertEqual(
            self.db.query(FoodListing).filter_by(id=self.listing.id).one()
            .available_quantity,
            5,
        )

    def test_booking_history_is_student_scoped_and_cancellation_is_role_limited(self):
        booking = self._make_booking(1)
        bookings = get_student_bookings(
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual([item.id for item in bookings], [booking.id])
        self.assertEqual(
            get_student_bookings(
                current_user=self.other_student,
                db=self.db,
            ),
            [],
        )

        with self.assertRaises(HTTPException) as wrong_student:
            cancel_student_booking(
                booking.id,
                current_user=self.other_student,
                db=self.db,
            )
        self.assertEqual(wrong_student.exception.status_code, 404)
        with self.assertRaises(HTTPException) as wrong_role:
            require_role(UserRole.STUDENT)(self.partner)
        self.assertEqual(wrong_role.exception.status_code, 403)

    def test_completed_bookings_cannot_be_cancelled_or_restore_stock(self):
        booking = self._make_booking(1)
        booking_record = self.db.query(Booking).filter_by(id=booking.id).one()
        booking_record.status = "completed"
        self.db.commit()

        with self.assertRaises(HTTPException) as not_cancellable:
            cancel_student_booking(
                booking.id,
                current_user=self.student,
                db=self.db,
            )
        self.assertEqual(not_cancellable.exception.status_code, 409)
        self.db.expire_all()
        self.assertEqual(
            self.db.query(FoodListing).filter_by(id=self.listing.id).one()
            .available_quantity,
            4,
        )

    def test_simultaneous_reservations_cannot_oversell(self):
        self.db.query(FoodListing).filter_by(id=self.listing.id).update(
            {"available_quantity": 1},
            synchronize_session=False,
        )
        self.db.commit()
        listing_id = self.listing.id
        student_id = self.student.id
        descriptor, database_path = tempfile.mkstemp(suffix=".db")
        os.close(descriptor)
        concurrent_engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"timeout": 10},
        )
        Base.metadata.create_all(concurrent_engine)

        try:
            with Session(concurrent_engine) as seed_session:
                student = User(
                    id=student_id,
                    full_name="Concurrent student",
                    email="concurrent@example.com",
                    hashed_password="test-hash",
                    role="student",
                )
                partner = User(
                    id=100,
                    full_name="Partner",
                    email="concurrent-partner@example.com",
                    hashed_password="test-hash",
                    role="restaurant_partner",
                )
                seed_session.add_all([student, partner])
                seed_session.flush()
                restaurant = RestaurantProfile(
                    id=100,
                    owner_user_id=partner.id,
                    restaurant_name="Concurrent Cafe",
                    address="Campus",
                    campus_location="Campus",
                    contact_information="555-0100",
                )
                seed_session.add(restaurant)
                seed_session.flush()
                listing = FoodListing(
                    id=listing_id,
                    restaurant_id=restaurant.id,
                    food_name="One portion",
                    description="One portion left",
                    category="meals",
                    available_quantity=1,
                    regular_price=Decimal("10.00"),
                    discounted_price=Decimal("5.00"),
                    pickup_start_time=time(11, 0),
                    pickup_end_time=time(14, 0),
                    location="Campus",
                    status="published",
                )
                seed_session.add(listing)
                seed_session.commit()

            barrier = threading.Barrier(2)
            outcomes = []
            outcome_lock = threading.Lock()

            def reserve():
                with Session(concurrent_engine) as session:
                    barrier.wait()
                    try:
                        result = create_student_booking(
                            BookingCreate(listing_id=listing_id, quantity=1),
                            current_user=SimpleNamespace(id=student_id),
                            db=session,
                        )
                        outcome = ("created", result.id)
                    except HTTPException as error:
                        outcome = ("rejected", error.status_code)
                    with outcome_lock:
                        outcomes.append(outcome)

            workers = [
                threading.Thread(target=reserve),
                threading.Thread(target=reserve),
            ]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(timeout=15)

            self.assertTrue(all(not worker.is_alive() for worker in workers))
            self.assertEqual(
                sorted(outcome[0] for outcome in outcomes),
                ["created", "rejected"],
            )
            with Session(concurrent_engine) as session:
                self.assertEqual(
                    session.query(FoodListing)
                    .filter_by(id=listing_id)
                    .one()
                    .available_quantity,
                    0,
                )
                self.assertEqual(session.query(Booking).count(), 1)
        finally:
            concurrent_engine.dispose()
            os.remove(database_path)


if __name__ == "__main__":
    unittest.main()
