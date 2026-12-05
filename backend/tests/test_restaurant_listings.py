import unittest
from datetime import date, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import Base
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.routers.restaurant_listings import (
    create_food_listing,
    get_food_listing,
    get_food_listings,
    pause_food_listing,
    publish_food_listing,
    remove_food_listing,
    resume_food_listing,
    update_food_listing,
)
from app.schemas.campus import FoodListingCreate, FoodListingUpdate


class RestaurantListingRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

        self.partner = self._create_user("partner@example.com", "restaurant_partner")
        self.other_partner = self._create_user(
            "other-partner@example.com",
            "restaurant_partner",
        )
        self.student = self._create_user("student@example.com", "student")
        self.restaurant = self._create_restaurant(self.partner, "Main restaurant")
        self.other_restaurant = self._create_restaurant(
            self.other_partner,
            "Other restaurant",
        )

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
        profile = RestaurantProfile(
            owner_user_id=owner.id,
            restaurant_name=name,
            address="Campus address",
            campus_location="North campus",
            contact_information="555-0100",
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def _payload(self, **overrides):
        values = {
            "food_name": "Vegetable biryani",
            "description": "Fresh surplus meal",
            "category": "meals",
            "available_quantity": 3,
            "regular_price": Decimal("12.00"),
            "discounted_price": Decimal("8.00"),
            "pickup_date": date.today() + timedelta(days=2),
            "pickup_start_time": time(12, 0),
            "pickup_end_time": time(14, 0),
            "location": "North campus pickup counter",
            "food_safety_information": None,
            "image_url": None,
        }
        values.update(overrides)
        return values

    def _create_listing(self, **overrides):
        return create_food_listing(
            FoodListingCreate(**self._payload(**overrides)),
            current_user=self.partner,
            db=self.db,
        )

    def test_create_list_update_publish_pause_resume_and_soft_remove(self):
        listing = self._create_listing()
        self.assertEqual(listing.restaurant_id, self.restaurant.id)
        self.assertEqual(listing.status, "draft")
        self.assertEqual(
            [item.id for item in get_food_listings(
                current_user=self.partner,
                db=self.db,
            )],
            [listing.id],
        )
        self.assertEqual(
            get_food_listing(
                listing.id,
                current_user=self.partner,
                db=self.db,
            ).id,
            listing.id,
        )

        with self.assertRaises(HTTPException) as publish_error:
            publish_food_listing(
                listing.id,
                current_user=self.partner,
                db=self.db,
            )
        self.assertEqual(publish_error.exception.status_code, 422)

        updated = update_food_listing(
            FoodListingUpdate(
                **self._payload(
                    description="Updated description",
                    food_safety_information="Contains dairy",
                )
            ),
            listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(updated.description, "Updated description")

        published = publish_food_listing(
            listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(published.status, "published")

        paused = pause_food_listing(
            listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(paused.status, "paused")

        resumed = resume_food_listing(
            listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(resumed.status, "published")

        response = remove_food_listing(
            listing.id,
            current_user=self.partner,
            db=self.db,
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(
            self.db.query(FoodListing).filter_by(id=listing.id).one().status,
            "removed",
        )
        self.assertEqual(
            get_food_listings(current_user=self.partner, db=self.db),
            [],
        )

    def test_partner_cannot_read_or_change_another_restaurants_listing(self):
        listing = self._create_listing()
        for operation in (
            lambda: get_food_listing(
                listing.id,
                current_user=self.other_partner,
                db=self.db,
            ),
            lambda: update_food_listing(
                FoodListingUpdate(**self._payload()),
                listing.id,
                current_user=self.other_partner,
                db=self.db,
            ),
        ):
            with self.subTest(operation=operation), self.assertRaises(HTTPException) as error:
                operation()
            self.assertEqual(error.exception.status_code, 404)

    def test_student_is_rejected_by_existing_role_authorization(self):
        role_check = require_role(UserRole.RESTAURANT_PARTNER)
        with self.assertRaises(HTTPException) as error:
            role_check(self.student)
        self.assertEqual(error.exception.status_code, 403)

    def test_client_cannot_supply_a_different_restaurant_id(self):
        values = self._payload()
        values["restaurant_id"] = self.other_restaurant.id
        with self.assertRaises(ValueError):
            FoodListingCreate(**values)

    def test_draft_can_omit_pickup_date_but_cannot_be_published_until_updated(self):
        listing = self._create_listing(pickup_date=None)
        self.assertIsNone(listing.pickup_date)
        with self.assertRaises(HTTPException) as error:
            publish_food_listing(listing.id, current_user=self.partner, db=self.db)
        self.assertEqual(error.exception.status_code, 422)
        updated = update_food_listing(FoodListingUpdate(**self._payload(pickup_date=date.today() + timedelta(days=1))),
            listing.id, current_user=self.partner, db=self.db)
        self.assertEqual(updated.pickup_date, date.today() + timedelta(days=1))

    def test_update_omitting_pickup_date_preserves_existing_date(self):
        listing = self._create_listing()
        expected_date = listing.pickup_date
        values = self._payload(description="Change without changing schedule")
        values.pop("pickup_date")
        updated = update_food_listing(FoodListingUpdate(**values), listing.id,
            current_user=self.partner, db=self.db)
        self.assertEqual(updated.pickup_date, expected_date)


if __name__ == "__main__":
    unittest.main()
