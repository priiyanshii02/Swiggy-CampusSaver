import unittest
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import Base
from app.models.event import CampusEvent
from app.models.event_order import EventOrder
from app.models.quotation import RestaurantQuotation
from app.models.quotation_request import QuotationRequest
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.routers.quotations import (
    accept_quotation,
    create_quotation_requests,
    get_event_order,
    get_event_quotations,
    get_restaurant_quotation_requests,
    submit_quotation,
    update_event_order_status,
    update_quotation_status,
)
from app.schemas.campus import (
    EventOrderStatusUpdate,
    QuotationRequestCreate,
    QuotationStatusUpdate,
    RestaurantQuotationCreate,
)


class BulkQuotationRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.organizer = self._user("organizer@example.test", "event_organizer")
        self.other_organizer = self._user(
            "other-organizer@example.test",
            "event_organizer",
        )
        self.partner = self._user("partner@example.test", "restaurant_partner")
        self.other_partner = self._user(
            "other-partner@example.test",
            "restaurant_partner",
        )
        self.student = self._user("student@example.test", "student")
        self.restaurant = self._restaurant(self.partner, "Campus Kitchen")
        self.other_restaurant = self._restaurant(
            self.other_partner,
            "North Cafe",
        )
        self.event = CampusEvent(
            organizer_id=self.organizer.id,
            event_name="Campus Food Fair",
            description="A campus event",
            event_date=date.today() + timedelta(days=10),
            start_time=time(10, 0),
            end_time=time(15, 0),
            venue="Main Hall",
            campus_location="North Campus",
            expected_attendees=100,
            food_requirements="Lunch",
            dietary_preferences="Vegetarian",
            special_instructions="No disposable plates",
            budget=Decimal("1500.00"),
            status="open",
        )
        self.db.add(self.event)
        self.db.commit()
        self.db.refresh(self.event)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _user(self, email, role):
        user = User(
            full_name=email.split("@")[0],
            email=email,
            hashed_password="test-hash",
            role=role,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def _restaurant(self, owner, name):
        restaurant = RestaurantProfile(
            owner_user_id=owner.id,
            restaurant_name=name,
            address="Campus Road",
            campus_location="North Campus",
            contact_information="555-0100",
            approval_status="approved",
        )
        self.db.add(restaurant)
        self.db.flush()
        return restaurant

    def _create_requests(self, restaurant_ids=None, **overrides):
        values = {
            "restaurant_ids": restaurant_ids or [self.restaurant.id],
            "required_quantities": {"lunch": 100},
            "fulfillment_type": "delivery",
            "fulfillment_details": "Deliver to Main Hall",
        }
        values.update(overrides)
        return create_quotation_requests(
            QuotationRequestCreate(**values),
            event_id=self.event.id,
            current_user=self.organizer,
            db=self.db,
        )

    def _submit_quote(self, request_id, partner=None, **overrides):
        values = {
            "quoted_amount": Decimal("1000.00"),
            "food_details": "Vegetarian lunch boxes",
            "menu_description": "Rice, dal, vegetables, and fruit",
            "quantity_offered": 100,
            "pricing_unit": "per_item",
            "price_per_unit": Decimal("10.00"),
            "additional_charges": Decimal("0.00"),
            "preparation_delivery_details": "Delivered 30 minutes early",
            "terms_and_conditions": "Final headcount due 24 hours before",
            "valid_until": datetime.now(timezone.utc) + timedelta(days=2),
        }
        values.update(overrides)
        return submit_quotation(
            RestaurantQuotationCreate(**values),
            request_id=request_id,
            current_user=partner or self.partner,
            db=self.db,
        )

    def test_requests_are_sent_to_selected_restaurants_only(self):
        created = self._create_requests(
            [self.restaurant.id, self.other_restaurant.id],
        )
        self.assertEqual(len(created), 2)
        self.assertEqual(
            {item["restaurant_name"] for item in created},
            {"Campus Kitchen", "North Cafe"},
        )
        own_inbox = get_restaurant_quotation_requests(
            request_status=None,
            current_user=self.partner,
            db=self.db,
        )
        other_inbox = get_restaurant_quotation_requests(
            request_status=None,
            current_user=self.other_partner,
            db=self.db,
        )
        self.assertEqual(len(own_inbox), 1)
        self.assertEqual(len(other_inbox), 1)
        self.assertNotEqual(own_inbox[0]["id"], other_inbox[0]["id"])

    def test_quote_submission_comparison_and_single_acceptance(self):
        request = self._create_requests()[0]
        quote = self._submit_quote(request["id"])
        self.assertEqual(quote.status, "submitted")
        self.assertEqual(
            get_event_quotations(
                event_id=self.event.id,
                current_user=self.organizer,
                db=self.db,
            )[0]["restaurant_name"],
            "Campus Kitchen",
        )

        order = accept_quotation(
            quotation_id=quote.id,
            current_user=self.organizer,
            db=self.db,
        )
        self.assertEqual(order["accepted_quotation_id"], quote.id)
        self.assertEqual(order["total_amount"], Decimal("1000.00"))
        self.assertEqual(self.db.query(EventOrder).count(), 1)
        self.assertEqual(
            get_event_order(
                event_id=self.event.id,
                current_user=self.organizer,
                db=self.db,
            )["id"],
            order["id"],
        )
        with self.assertRaises(HTTPException) as duplicate:
            accept_quotation(
                quotation_id=quote.id,
                current_user=self.organizer,
                db=self.db,
            )
        self.assertEqual(duplicate.exception.status_code, 409)

    def test_only_event_owner_can_accept_or_read_comparison(self):
        request = self._create_requests()[0]
        quote = self._submit_quote(request["id"])
        with self.assertRaises(HTTPException) as hidden:
            get_event_quotations(
                event_id=self.event.id,
                current_user=self.other_organizer,
                db=self.db,
            )
        self.assertEqual(hidden.exception.status_code, 404)
        with self.assertRaises(HTTPException) as unauthorized:
            accept_quotation(
                quotation_id=quote.id,
                current_user=self.other_organizer,
                db=self.db,
            )
        self.assertEqual(unauthorized.exception.status_code, 404)
        with self.assertRaises(HTTPException):
            accept_quotation(
                quotation_id=quote.id,
                current_user=self.student,
                db=self.db,
            )
        with self.assertRaises(HTTPException):
            require_role(UserRole.EVENT_ORGANIZER)(self.student)

    def test_partner_cannot_submit_for_another_restaurants_request(self):
        request = self._create_requests()[0]
        with self.assertRaises(HTTPException) as hidden:
            self._submit_quote(request["id"], partner=self.other_partner)
        self.assertEqual(hidden.exception.status_code, 404)

    def test_budget_and_expiry_prevent_acceptance(self):
        request = self._create_requests(budget=Decimal("500.00"))[0]
        quote = self._submit_quote(request["id"])
        with self.assertRaises(HTTPException) as over_budget:
            accept_quotation(
                quotation_id=quote.id,
                current_user=self.organizer,
                db=self.db,
            )
        self.assertEqual(over_budget.exception.status_code, 409)
        self.assertEqual(self.db.query(EventOrder).count(), 0)

        expired_request = self._create_requests(
            budget=Decimal("1500.00"),
        )[0]
        expired_quote = self._submit_quote(expired_request["id"])
        expired_quote.valid_until = datetime.now(timezone.utc) - timedelta(
            minutes=1
        )
        expired_quote.status = "submitted"
        expired_quote.request.status = "submitted"
        self.db.commit()
        with self.assertRaises(HTTPException) as expired:
            accept_quotation(
                quotation_id=expired_quote.id,
                current_user=self.organizer,
                db=self.db,
            )
        self.assertEqual(expired.exception.status_code, 409)
        self.assertEqual(expired_quote.status, "expired")

    def test_status_transitions_and_event_order_tracking(self):
        request = self._create_requests()[0]
        quote = self._submit_quote(request["id"])
        updated = update_quotation_status(
            QuotationStatusUpdate(status="under_review"),
            quotation_id=quote.id,
            current_user=self.organizer,
            db=self.db,
        )
        self.assertEqual(updated["status"], "under_review")
        with self.assertRaises(HTTPException):
            update_quotation_status(
                QuotationStatusUpdate(status="withdrawn"),
                quotation_id=quote.id,
                current_user=self.organizer,
                db=self.db,
            )
        order = accept_quotation(
            quotation_id=quote.id,
            current_user=self.organizer,
            db=self.db,
        )
        for next_status in ("preparing", "ready", "completed"):
            order = update_event_order_status(
                EventOrderStatusUpdate(status=next_status),
                order_id=order["id"],
                current_user=self.partner,
                db=self.db,
            )
            self.assertEqual(order["status"], next_status)
        with self.assertRaises(HTTPException):
            update_event_order_status(
                EventOrderStatusUpdate(status="cancelled"),
                order_id=order["id"],
                current_user=self.organizer,
                db=self.db,
            )
        with self.assertRaises(HTTPException) as cross_restaurant:
            update_event_order_status(
                EventOrderStatusUpdate(status="preparing"),
                order_id=order["id"],
                current_user=self.other_partner,
                db=self.db,
            )
        self.assertEqual(cross_restaurant.exception.status_code, 404)

    def test_invalid_offer_prices_quantities_and_dates_are_rejected(self):
        base = {
            "quoted_amount": Decimal("1000.00"),
            "food_details": "Lunch",
            "quantity_offered": 100,
            "pricing_unit": "per_item",
            "price_per_unit": Decimal("10.00"),
            "additional_charges": Decimal("0.00"),
            "preparation_delivery_details": "Delivery",
            "valid_until": datetime.now(timezone.utc) + timedelta(days=1),
        }
        with self.assertRaises(ValidationError):
            RestaurantQuotationCreate(**{**base, "quantity_offered": 0})
        with self.assertRaises(ValidationError):
            RestaurantQuotationCreate(**{**base, "quoted_amount": Decimal("1.00")})
        with self.assertRaises(ValidationError):
            RestaurantQuotationCreate(
                **{
                    **base,
                    "valid_until": datetime.now(timezone.utc)
                    - timedelta(minutes=1),
                }
            )
        with self.assertRaises(ValidationError):
            QuotationRequestCreate(
                restaurant_ids=[self.restaurant.id],
                required_quantities={"lunch": -1},
                fulfillment_type="pickup",
                fulfillment_details="Pick up",
            )
        with self.assertRaises(ValidationError):
            QuotationRequestCreate(
                restaurant_ids=[self.restaurant.id, self.restaurant.id],
                required_quantities={"lunch": 10},
                fulfillment_type="pickup",
                fulfillment_details="Pick up",
            )


if __name__ == "__main__":
    unittest.main()
