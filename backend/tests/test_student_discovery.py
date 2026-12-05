import unittest
from datetime import date, datetime, time, timedelta, timezone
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
from app.routers.student_discovery import (
    get_student_categories,
    get_student_listing,
    get_student_listings,
)


class StudentDiscoveryRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.student = self._create_user("student@example.com", "student")
        self.partner = self._create_user(
            "partner@example.com",
            "restaurant_partner",
        )
        self.restaurant = self._create_restaurant(
            self.partner,
            "Campus Cafe",
            "North Campus",
        )
        self.other_partner = self._create_user(
            "other@example.com",
            "restaurant_partner",
        )
        self.other_restaurant = self._create_restaurant(
            self.other_partner,
            "Quick Bites",
            "South Campus",
        )
        self.wrap = self._create_listing(
            self.restaurant,
            food_name="Fresh herb wrap",
            description="A fresh lunch with garden herbs",
            category="meals",
            quantity=4,
            regular_price="10.00",
            discounted_price="5.00",
            location="North Hall counter",
            pickup_start=time(11, 0),
            pickup_end=time(13, 0),
            created_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )
        self.drink = self._create_listing(
            self.other_restaurant,
            food_name="Iced tea",
            description="Chilled lemon drink",
            category="beverages",
            quantity=2,
            regular_price="8.00",
            discounted_price="6.00",
            location="South Hall",
            pickup_start=time(13, 0),
            pickup_end=time(15, 0),
            created_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        )
        self.sold_out = self._create_listing(
            self.restaurant,
            food_name="Sold out bowl",
            description="No portions remain",
            category="meals",
            quantity=0,
            regular_price="10.00",
            discounted_price="5.00",
            location="North Hall counter",
            pickup_start=time(11, 0),
            pickup_end=time(13, 0),
        )
        self.paused = self._create_listing(
            self.restaurant,
            food_name="Paused special",
            status="paused",
        )
        self.draft = self._create_listing(
            self.restaurant,
            food_name="Unpublished plate",
            status="draft",
        )
        self.removed = self._create_listing(
            self.restaurant,
            food_name="Removed plate",
            status="removed",
        )
        self.legacy_available = self._create_listing(
            self.other_restaurant,
            food_name="Legacy listing",
            status="available",
            created_at=datetime(2026, 12, 3, tzinfo=timezone.utc),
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

    def _create_restaurant(self, owner, name, campus):
        restaurant = RestaurantProfile(
            owner_user_id=owner.id,
            restaurant_name=name,
            address=f"{campus} address",
            campus_location=campus,
            contact_information="555-0100",
        )
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def _create_listing(
        self,
        restaurant,
        *,
        food_name,
        description="Fresh surplus food",
        category="snacks",
        quantity=2,
        regular_price="12.00",
        discounted_price="8.00",
        location="Campus pickup counter",
        pickup_start=time(12, 0),
        pickup_end=time(14, 0),
        status="published",
        created_at=None,
        pickup_date=None,
    ):
        listing = FoodListing(
            restaurant_id=restaurant.id,
            food_name=food_name,
            description=description,
            category=category,
            available_quantity=quantity,
            regular_price=Decimal(regular_price),
            discounted_price=Decimal(discounted_price),
            pickup_start_time=pickup_start,
            pickup_end_time=pickup_end,
            pickup_date=pickup_date,
            location=location,
            food_safety_information="Contains no declared allergens",
            status=status,
        )
        if created_at is not None:
            listing.created_at = created_at
        self.db.add(listing)
        self.db.flush()
        return listing

    def _list(self, **filters):
        values = {
            "q": None,
            "category": None,
            "min_price": None,
            "max_price": None,
            "location": None,
            "restaurant": None,
            "pickup_time": None,
            "available_only": True,
            "sort_by": "newest",
            "page": 1,
            "page_size": 12,
        }
        values.update(filters)
        return get_student_listings(
            current_user=self.student,
            db=self.db,
            **values,
        )

    def test_only_discoverable_listings_are_browsable(self):
        response = self._list()
        listing_ids = {item.id for item in response.items}

        self.assertEqual(response.total, 3)
        self.assertEqual(
            listing_ids,
            {self.wrap.id, self.drink.id, self.legacy_available.id},
        )
        self.assertNotIn(self.sold_out.id, listing_ids)
        self.assertNotIn(self.paused.id, listing_ids)
        self.assertNotIn(self.draft.id, listing_ids)
        self.assertNotIn(self.removed.id, listing_ids)
        self.assertEqual(
            next(item for item in response.items if item.id == self.wrap.id)
            .restaurant_name,
            "Campus Cafe",
        )

    def test_search_covers_food_description_category_and_restaurant(self):
        for search in ("herb", "garden", "meals", "Campus Cafe"):
            with self.subTest(search=search):
                response = self._list(q=search)
                self.assertEqual(
                    [item.id for item in response.items],
                    [self.wrap.id],
                )

    def test_combined_filters_apply_to_database_query(self):
        response = self._list(
            q="garden",
            category="meals",
            min_price=Decimal("4.00"),
            max_price=Decimal("6.00"),
            location="North",
            restaurant="Cafe",
            pickup_time=time(12, 0),
        )

        self.assertEqual(
            [item.id for item in response.items],
            [self.wrap.id],
        )

    def test_price_location_restaurant_pickup_and_category_filters(self):
        cases = (
            (
                {"min_price": Decimal("5.50"), "max_price": Decimal("6.00")},
                {self.drink.id},
            ),
            ({"max_price": Decimal("5.00")}, {self.wrap.id}),
            (
                {"location": "south campus"},
                {self.drink.id, self.legacy_available.id},
            ),
            (
                {"restaurant": "quick"},
                {self.drink.id, self.legacy_available.id},
            ),
            ({"pickup_time": time(14, 30)}, {self.drink.id}),
            ({"category": "BEVERAGES"}, {self.drink.id}),
            ({"pickup_time": time(16, 0)}, set()),
        )
        for filters, expected_ids in cases:
            with self.subTest(filters=filters):
                response = self._list(**filters)
                self.assertEqual(
                    {item.id for item in response.items},
                    expected_ids,
                )

    def test_sorting_uses_discount_percentage_and_discounted_price(self):
        low_to_high = self._list(sort_by="price_asc")
        high_to_low = self._list(sort_by="price_desc")
        highest_discount = self._list(sort_by="discount_desc")
        newest = self._list(sort_by="newest")

        self.assertEqual(
            [item.id for item in low_to_high.items],
            [self.wrap.id, self.drink.id, self.legacy_available.id],
        )
        self.assertEqual(
            [item.id for item in high_to_low.items],
            [self.legacy_available.id, self.drink.id, self.wrap.id],
        )
        self.assertEqual(highest_discount.items[0].id, self.wrap.id)
        self.assertEqual(
            [item.id for item in newest.items],
            [self.legacy_available.id, self.drink.id, self.wrap.id],
        )

    def test_pagination_and_categories_reflect_visible_food(self):
        first_page = self._list(page=1, page_size=1)
        second_page = self._list(page=2, page_size=1)
        categories = get_student_categories(
            current_user=self.student,
            db=self.db,
        )

        self.assertEqual(first_page.total, 3)
        self.assertEqual(first_page.pages, 3)
        self.assertEqual(first_page.page, 1)
        self.assertEqual(second_page.page, 2)
        self.assertNotEqual(first_page.items[0].id, second_page.items[0].id)
        self.assertEqual(
            categories.categories,
            ["beverages", "meals", "snacks"],
        )

    def test_unavailable_food_is_not_mislabeled_or_returned_by_default(self):
        available_only = self._list()
        sold_out_included = self._list(available_only=False)
        sold_out = next(
            item
            for item in sold_out_included.items
            if item.id == self.sold_out.id
        )

        self.assertNotIn(
            self.sold_out.id,
            {item.id for item in available_only.items},
        )
        self.assertEqual(sold_out.availability_status, "sold_out")
        self.assertEqual(sold_out.available_quantity, 0)

    def test_detail_hides_paused_removed_and_missing_listings(self):
        visible_listing_id = getattr(self.wrap, "id")
        visible = get_student_listing(
            visible_listing_id,
            current_user=self.student,
            db=self.db,
        )
        self.assertEqual(visible.id, visible_listing_id)

        hidden_listing_ids = (
            getattr(self.paused, "id"),
            getattr(self.removed, "id"),
            99999,
        )
        for listing_id in hidden_listing_ids:
            with self.subTest(listing_id=listing_id):
                with self.assertRaises(HTTPException) as error:
                    get_student_listing(
                        listing_id,
                        current_user=self.student,
                        db=self.db,
                    )
                self.assertEqual(error.exception.status_code, 404)

    def test_invalid_price_range_and_non_student_role_are_rejected(self):
        with self.assertRaises(HTTPException) as invalid_prices:
            self._list(
                min_price=Decimal("8.00"),
                max_price=Decimal("4.00"),
            )
        self.assertEqual(invalid_prices.exception.status_code, 422)

        role_check = require_role(UserRole.STUDENT)
        with self.assertRaises(HTTPException) as forbidden:
            role_check(self.partner)
        self.assertEqual(forbidden.exception.status_code, 403)

    def test_expired_pickup_dates_and_times_are_not_discoverable(self):
        expired_date = self._create_listing(self.restaurant, food_name="Past date", pickup_date=date.today() - timedelta(days=1))
        expired_time = self._create_listing(self.restaurant, food_name="Past time", pickup_date=date.today(),
            pickup_start=time(0, 1), pickup_end=time(0, 2))
        future = self._create_listing(self.restaurant, food_name="Future date", pickup_date=date.today() + timedelta(days=1))
        self.db.commit()
        visible = self._list(available_only=False)
        visible_ids = {item.id for item in visible.items}
        self.assertNotIn(expired_date.id, visible_ids)
        self.assertNotIn(expired_time.id, visible_ids)
        self.assertIn(future.id, visible_ids)
        with self.assertRaises(HTTPException) as hidden:
            get_student_listing(expired_date.id, current_user=self.student, db=self.db)
        self.assertEqual(hidden.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
