import unittest
from datetime import date, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import Base
from app.models.booking import Booking
from app.models.inventory_movement import InventoryMovement
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.routers.restaurant_inventory import (
    adjust_restaurant_listing_inventory,
    get_restaurant_inventory,
    get_restaurant_inventory_history,
    get_restaurant_listing_inventory,
)
from app.routers.student_bookings import (
    cancel_student_booking,
    create_student_booking,
)
from app.schemas.campus import BookingCreate
from app.schemas.inventory import InventoryAdjustment
from app.services.inventory import record_inventory_movement


class RestaurantInventoryRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.partner = self._create_user("partner@example.test", "restaurant_partner")
        self.other_partner = self._create_user(
            "other@example.test",
            "restaurant_partner",
        )
        self.student = self._create_user("student@example.test", "student")
        self.restaurant = self._create_restaurant(self.partner, "Campus Cafe")
        self.other_restaurant = self._create_restaurant(
            self.other_partner,
            "Other Cafe",
        )
        self.listing = self._create_listing(self.restaurant, 5)
        self.other_listing = self._create_listing(self.other_restaurant, 2)
        record_inventory_movement(
            self.db,
            listing_id=self.listing.id,
            booking_id=None,
            movement_type="initial_stock",
            previous_quantity=0,
            new_quantity=5,
            reason="Initial available stock for food listing",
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
            address="Campus",
            campus_location="North Campus",
            contact_information="555-0100",
        )
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def _create_listing(self, restaurant, quantity):
        listing = FoodListing(
            restaurant_id=restaurant.id,
            food_name="Fresh wrap",
            description="A fresh meal",
            category="meals",
            available_quantity=quantity,
            regular_price=Decimal("10.00"),
            discounted_price=Decimal("6.00"),
            pickup_date=date.today() + timedelta(days=2),
            pickup_start_time=time(11, 0),
            pickup_end_time=time(14, 0),
            location="North Hall",
            food_safety_information="Contains dairy",
            status="published",
        )
        self.db.add(listing)
        self.db.flush()
        return listing

    def _adjust(self, listing_id, quantity, owner=None, reason="Stock count verified"):
        return adjust_restaurant_listing_inventory(
            InventoryAdjustment(
                available_quantity=quantity,
                reason=reason,
            ),
            listing_id=listing_id,
            current_user=owner or self.partner,
            db=self.db,
        )

    def _book(self, quantity):
        return create_student_booking(
            BookingCreate(
                listing_id=self.listing.id,
                quantity=quantity,
            ),
            current_user=self.student,
            db=self.db,
        )

    def test_booking_and_cancellation_update_available_reserved_and_history(self):
        booking = self._book(3)
        inventory = get_restaurant_listing_inventory(
            self.listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(inventory.total_quantity, 5)
        self.assertEqual(inventory.available_quantity, 2)
        self.assertEqual(inventory.reserved_quantity, 3)

        movements = get_restaurant_inventory_history(
            self.listing.id,
            page=1,
            page_size=20,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(
            [movement.movement_type for movement in movements],
            ["booking_reserved", "initial_stock"],
        )
        self.assertEqual(movements[0].quantity_change, -3)
        self.assertEqual(movements[0].previous_quantity, 5)
        self.assertEqual(movements[0].new_quantity, 2)

        cancelled = cancel_student_booking(
            booking.id,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual(cancelled.status, "cancelled")
        with self.assertRaises(HTTPException):
            cancel_student_booking(
                booking.id,
                current_user=self.student,
                db=self.db,
            )
        self.db.expire_all()

        inventory = get_restaurant_listing_inventory(
            self.listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(inventory.available_quantity, 5)
        self.assertEqual(inventory.reserved_quantity, 0)
        self.assertEqual(inventory.total_quantity, 5)
        self.assertEqual(
            self.db.query(InventoryMovement)
            .filter_by(booking_id=booking.id, movement_type="booking_cancelled")
            .count(),
            1,
        )

    def test_completed_booking_remains_consumed_and_cannot_restore_stock(self):
        booking = self._book(2)
        record = self.db.query(Booking).filter_by(id=booking.id).one()
        record.status = "completed"
        self.db.commit()

        with self.assertRaises(HTTPException):
            cancel_student_booking(
                booking.id,
                current_user=self.student,
                db=self.db,
            )
        inventory = get_restaurant_listing_inventory(
            self.listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(inventory.available_quantity, 3)
        self.assertEqual(inventory.reserved_quantity, 0)
        self.assertEqual(inventory.total_quantity, 5)
        self.assertEqual(
            self.db.query(InventoryMovement)
            .filter_by(booking_id=booking.id, movement_type="booking_cancelled")
            .count(),
            0,
        )

    def test_booking_that_uses_last_item_marks_listing_sold_out(self):
        booking = self._book(5)
        self.db.expire_all()
        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        self.assertEqual(listing.available_quantity, 0)
        self.assertEqual(listing.status, "sold_out")
        self.assertTrue(
            get_restaurant_listing_inventory(
                listing.id,
                current_user=self.partner,
                db=self.db,
            ).sold_out
        )

        with self.assertRaises(HTTPException):
            self._book(1)
        cancel_student_booking(
            booking.id,
            current_user=self.student,
            db=self.db,
        )
        self.db.expire_all()
        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        self.assertEqual(listing.available_quantity, 5)
        self.assertEqual(listing.status, "published")

    def test_manual_adjustments_update_status_and_reject_negative_values(self):
        with self.assertRaises(ValidationError):
            InventoryAdjustment(available_quantity=-1, reason="Correction")
        with self.assertRaises(ValidationError):
            InventoryAdjustment(available_quantity=2, reason="  ")

        sold_out = self._adjust(self.listing.id, 0)
        self.assertEqual(sold_out.available_quantity, 0)
        self.assertTrue(sold_out.sold_out)
        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        self.assertEqual(listing.status, "sold_out")

        with self.assertRaises(HTTPException) as unavailable:
            self._book(1)
        self.assertEqual(unavailable.exception.status_code, 409)

        resumed = self._adjust(self.listing.id, 4)
        self.assertEqual(resumed.available_quantity, 4)
        self.assertEqual(resumed.listing_status, "published")
        self.assertEqual(resumed.total_quantity, 4)

        movements = get_restaurant_inventory_history(
            self.listing.id,
            page=1,
            page_size=20,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(
            [movement.movement_type for movement in movements[:2]],
            ["manual_adjustment", "manual_adjustment"],
        )
        self.assertEqual(movements[0].quantity_change, 4)
        self.assertEqual(movements[1].quantity_change, -5)

    def test_sold_out_listing_is_not_republished_with_invalid_food_safety(self):
        self._adjust(self.listing.id, 0)
        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        listing.food_safety_information = " "
        self.db.commit()

        with self.assertRaises(HTTPException) as invalid_listing:
            self._adjust(self.listing.id, 2)
        self.assertEqual(invalid_listing.exception.status_code, 422)
        self.db.expire_all()
        listing = self.db.query(FoodListing).filter_by(id=self.listing.id).one()
        self.assertEqual(listing.status, "sold_out")
        self.assertEqual(listing.available_quantity, 0)

    def test_partner_inventory_is_scoped_to_owned_restaurant(self):
        inventory = get_restaurant_inventory(
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual([item.listing_id for item in inventory], [self.listing.id])

        with self.assertRaises(HTTPException) as hidden:
            get_restaurant_listing_inventory(
                self.other_listing.id,
                current_user=self.partner,
                db=self.db,
            )
        self.assertEqual(hidden.exception.status_code, 404)

        with self.assertRaises(HTTPException) as forbidden:
            require_role(UserRole.RESTAURANT_PARTNER)(self.student)
        self.assertEqual(forbidden.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
