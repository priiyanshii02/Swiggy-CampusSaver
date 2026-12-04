import unittest
from datetime import time
from decimal import Decimal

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
from app.routers.orders import (
    cancel_student_order,
    get_restaurant_order,
    get_restaurant_orders,
    get_student_order,
    get_student_orders,
    update_restaurant_order_status,
)
from app.routers.student_bookings import create_student_booking
from app.schemas.campus import BookingCreate
from app.schemas.student_booking import RestaurantOrderStatusUpdate


class OrderLifecycleRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.student = self._create_user("student@example.com", "student")
        self.other_student = self._create_user(
            "other-student@example.com",
            "student",
        )
        self.partner = self._create_user(
            "partner@example.com",
            "restaurant_partner",
        )
        self.other_partner = self._create_user(
            "other-partner@example.com",
            "restaurant_partner",
        )
        self.restaurant = self._create_restaurant(self.partner, "Campus Cafe")
        self.other_restaurant = self._create_restaurant(
            self.other_partner,
            "Other Cafe",
        )
        self.listing = self._create_listing(self.restaurant)
        self.other_listing = self._create_listing(
            self.other_restaurant,
            food_name="Other meal",
        )
        self.db.commit()
        self.order = self._create_order(self.student, self.listing)
        self.other_order = self._create_order(
            self.other_student,
            self.other_listing,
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

    def _create_restaurant(self, owner, name):
        restaurant = RestaurantProfile(
            owner_user_id=owner.id,
            restaurant_name=name,
            address="Campus address",
            campus_location="North Campus",
            contact_information="555-0100",
        )
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def _create_listing(self, restaurant, food_name="Veggie meal"):
        listing = FoodListing(
            restaurant_id=restaurant.id,
            food_name=food_name,
            description="Fresh surplus meal",
            category="meals",
            available_quantity=8,
            regular_price=Decimal("10.00"),
            discounted_price=Decimal("6.00"),
            pickup_start_time=time(11, 0),
            pickup_end_time=time(14, 0),
            location="North Hall counter",
            status="published",
        )
        self.db.add(listing)
        self.db.flush()
        return listing

    def _create_order(self, student, listing, quantity=2):
        return create_student_booking(
            BookingCreate(listing_id=listing.id, quantity=quantity),
            current_user=student,
            db=self.db,
        )

    def _update_status(self, order_id, next_status, user=None):
        return update_restaurant_order_status(
            RestaurantOrderStatusUpdate(status=next_status),
            order_id=order_id,
            current_user=user or self.partner,
            db=self.db,
        )

    def test_all_permitted_restaurant_transitions(self):
        order = self._update_status(self.order.id, "confirmed")
        self.assertEqual(order.status, "confirmed")
        for next_status, expected_status in (
            ("ready_for_pickup", "ready_for_pickup"),
            ("completed", "completed"),
        ):
            order = self._update_status(order.id, next_status)
            self.assertEqual(order.status, expected_status)

    def test_invalid_transitions_and_partner_cancellation_are_rejected(self):
        invalid_targets = ("ready_for_pickup", "completed")
        for target in invalid_targets:
            with self.subTest(target=target):
                with self.assertRaises(HTTPException) as error:
                    self._update_status(self.order.id, target)
                self.assertEqual(error.exception.status_code, 409)

        self._update_status(self.order.id, "confirmed")
        with self.assertRaises(HTTPException) as skip_ready:
            self._update_status(self.order.id, "completed")
        self.assertEqual(skip_ready.exception.status_code, 409)

        with self.assertRaises(ValidationError):
            RestaurantOrderStatusUpdate(status="cancelled")

    def test_student_cannot_change_status_but_can_cancel_eligible_order(self):
        with self.assertRaises(HTTPException) as forbidden:
            require_role(UserRole.RESTAURANT_PARTNER)(self.student)
        self.assertEqual(forbidden.exception.status_code, 403)

        cancelled = cancel_student_order(
            self.order.id,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual(cancelled.status, "cancelled")
        self.db.expire_all()
        remaining = self.db.query(FoodListing).filter_by(
            id=self.listing.id
        ).one().available_quantity
        self.assertEqual(remaining, 8)

    def test_order_views_are_scoped_by_student_and_restaurant(self):
        student_orders = get_student_orders(
            order_status=None,
            page=1,
            page_size=20,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual([order.id for order in student_orders], [self.order.id])

        partner_orders = get_restaurant_orders(
            order_status=None,
            page=1,
            page_size=20,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual([order.id for order in partner_orders], [self.order.id])
        self.assertEqual(partner_orders[0].student_name, "student")
        self.assertNotIn("email", partner_orders[0].model_dump())

        self.assertEqual(
            get_restaurant_order(
                self.order.id,
                current_user=self.partner,
                db=self.db,
            ).id,
            self.order.id,
        )
        with self.assertRaises(HTTPException) as other_student_order:
            get_student_order(
                self.other_order.id,
                current_user=self.student,
                db=self.db,
            )
        self.assertEqual(other_student_order.exception.status_code, 404)

        with self.assertRaises(HTTPException) as other_restaurant_order:
            get_restaurant_order(
                self.order.id,
                current_user=self.other_partner,
                db=self.db,
            )
        self.assertEqual(other_restaurant_order.exception.status_code, 404)
        with self.assertRaises(HTTPException) as other_restaurant_update:
            self._update_status(
                self.order.id,
                "confirmed",
                user=self.other_partner,
            )
        self.assertEqual(other_restaurant_update.exception.status_code, 404)

    def test_status_filter_and_removed_listing_keep_historical_orders_visible(self):
        confirmed = self._update_status(self.order.id, "confirmed")
        filtered = get_student_orders(
            order_status="confirmed",
            page=1,
            page_size=20,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual([order.id for order in filtered], [confirmed.id])

        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        listing.status = "removed"
        self.db.commit()
        historical = get_student_order(
            confirmed.id,
            current_user=self.student,
            db=self.db,
        )
        partner_historical = get_restaurant_order(
            confirmed.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(historical.status, "confirmed")
        self.assertEqual(partner_historical.status, "confirmed")

    def test_legacy_no_show_is_readable_but_has_no_transition(self):
        booking = self.db.query(Booking).filter_by(id=self.order.id).one()
        booking.status = "no_show"
        self.db.commit()

        order = get_restaurant_order(
            self.order.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(order.status, "no_show")
        with self.assertRaises(HTTPException) as invalid:
            self._update_status(self.order.id, "confirmed")
        self.assertEqual(invalid.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
