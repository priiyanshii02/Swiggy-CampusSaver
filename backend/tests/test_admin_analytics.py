import unittest
from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.connection import Base
from app.models.admin_audit import AdminAuditLog
from app.models.booking import Booking
from app.models.event import CampusEvent
from app.models.event_order import EventOrder
from app.models.inventory_movement import InventoryMovement
from app.models.listing import FoodListing
from app.models.quotation import RestaurantQuotation
from app.models.quotation_request import QuotationRequest
from app.models.report import IssueReport
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.services.admin_analytics_service import (
    get_admin_events, get_admin_overview, get_admin_restaurants, get_admin_trends,
)
from app.services.pickup_schedule import LOCAL_TZ
from app.services.waste_analytics_service import get_platform_waste_analytics


class AdminAnalyticsServiceTests(unittest.TestCase):
    NOW = datetime(2026, 12, 5, 12, tzinfo=LOCAL_TZ)

    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.admin = self._user("admin", "admin")
        self.owner = self._user("owner", "restaurant_partner")
        self.owner2 = self._user("owner2", "restaurant_partner")
        self.student = self._user("student", "student")
        self.organizer = self._user("organizer", "event_organizer")
        self.r1 = self._restaurant(self.owner, "Alpha Cafe", "approved")
        self.r2 = self._restaurant(self.owner2, "Beta Cafe", "suspended")
        self.listing = self._listing(self.r1, "published", "meals", 3, date(2026, 12, 4))
        self.draft = self._listing(self.r1, "draft", "snacks", 4, None)
        self.sold = self._listing(self.r2, "sold_out", "meals", 0, date(2026, 12, 8))
        self._create_activity()
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _utc(self):
        return self.NOW.astimezone(timezone.utc)

    def _user(self, name, role):
        user = User(full_name=name, email=f"{name}@private.example", hashed_password="never-return-this",
            role=role, is_active=name != "owner2", created_at=self._utc())
        self.db.add(user)
        self.db.flush()
        return user

    def _restaurant(self, owner, name, status):
        profile = RestaurantProfile(owner_user_id=owner.id, restaurant_name=name, address="Private address",
            campus_location="North", contact_information="Private contact", approval_status=status,
            created_at=self._utc())
        self.db.add(profile)
        self.db.flush()
        return profile

    def _listing(self, restaurant, status, category, quantity, pickup_date):
        listing = FoodListing(restaurant_id=restaurant.id, food_name="Food", description="Meal", category=category,
            available_quantity=quantity, regular_price=Decimal("10"), discounted_price=Decimal("7"),
            pickup_date=pickup_date, pickup_start_time=time(10), pickup_end_time=time(14), location="North",
            food_safety_information="Stored", status=status, created_at=self._utc())
        self.db.add(listing)
        self.db.flush()
        return listing

    def _event(self, name, status, attendees, budget):
        event = CampusEvent(organizer_id=self.organizer.id, event_name=name, description="Event",
            event_date=date(2026, 12, 8), start_time=time(12), end_time=time(14), venue="Hall",
            campus_location="North", expected_attendees=attendees, food_requirements="Meals",
            budget=Decimal(budget), status=status, created_at=self._utc())
        self.db.add(event)
        self.db.flush()
        return event

    def _create_activity(self):
        statuses = ["pending", "confirmed", "ready_for_pickup", "completed", "cancelled", "no_show"]
        for index, status in enumerate(statuses):
            self.db.add(Booking(student_id=self.student.id, listing_id=self.listing.id, quantity=index + 1,
                unit_price=Decimal("5"), total_amount=Decimal((index + 1) * 5), status=status,
                booking_date=self._utc()))
        self.db.flush()
        self.db.add(InventoryMovement(listing_id=self.listing.id, movement_type="initial_stock",
            quantity_change=3, previous_quantity=0, new_quantity=3, reason="Initial stock", created_at=self._utc()))
        self.db.add(InventoryMovement(listing_id=self.sold.id, movement_type="initial_stock",
            quantity_change=0, previous_quantity=0, new_quantity=0, reason="Initial stock", created_at=self._utc()))
        self.open_event = self._event("Open event", "open", 30, "1000")
        self.completed_event = self._event("Completed event", "completed", 10, "500")
        self.cancelled_event = self._event("Cancelled event", "cancelled", 5, "100")
        request = QuotationRequest(event_id=self.open_event.id, organizer_id=self.organizer.id,
            restaurant_id=self.r1.id, food_requirements="Meals", required_quantities={"meal": 30},
            number_of_attendees=30, fulfillment_type="delivery", fulfillment_details="Hall",
            event_date=self.open_event.event_date, start_time=self.open_event.start_time, end_time=self.open_event.end_time,
            venue=self.open_event.venue, campus_location=self.open_event.campus_location,
            budget=self.open_event.budget, status="submitted", created_at=self._utc())
        self.db.add(request)
        self.db.flush()
        quote = RestaurantQuotation(request_id=request.id, event_id=self.open_event.id, restaurant_id=self.r1.id,
            quoted_amount=Decimal("500"), food_details="Meals", quantity_offered=30, pricing_unit="per_person",
            price_per_unit=Decimal("15"), additional_charges=Decimal("50"), valid_until=None,
            status="accepted", submission_date=self._utc())
        self.db.add(quote)
        self.db.flush()
        self.db.add(RestaurantQuotation(event_id=self.open_event.id, restaurant_id=self.r2.id,
            quoted_amount=Decimal("700"), food_details="Menu", status="submitted", submission_date=self._utc()))
        self.db.add(EventOrder(event_id=self.open_event.id, request_id=request.id,
            accepted_quotation_id=quote.id, restaurant_id=self.r1.id, total_amount=Decimal("500"),
            status="completed", created_at=self._utc()))
        self.db.add(IssueReport(reported_by=self.student.id, description="Private report text", status="pending", created_at=self._utc()))
        self.db.add(IssueReport(reported_by=self.student.id, description="Resolved report", status="resolved", created_at=self._utc()))
        self.db.add(AdminAuditLog(admin_id=self.admin.id, action_type="update", target_entity="restaurant",
            target_entity_id=self.r1.id, description="Private audit details", created_at=self._utc()))
        self.db.flush()

    def test_overview_aggregates_roles_statuses_finance_and_operational_counts(self):
        before = (self.db.query(User).count(), self.db.query(FoodListing).count(),
            self.db.query(Booking).count(), self.db.query(InventoryMovement).count(),
            self.db.query(CampusEvent).count(), self.db.query(RestaurantQuotation).count())
        result = get_admin_overview(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5), now=self.NOW)
        users = result["current_platform_totals"]["users"]
        self.assertEqual(users["current_registered_users"], 5)
        self.assertEqual(users["current_users_by_role"], {"student": 1, "restaurant_partner": 2, "event_organizer": 1, "admin": 1})
        self.assertEqual(users["account_status_current"], {"active": 4, "disabled": 1})
        restaurants = result["current_platform_totals"]["restaurants"]
        self.assertEqual(restaurants["current_total_profiles"], 2)
        self.assertEqual(restaurants["current_approval_status_distribution"]["approved"], 1)
        self.assertEqual(restaurants["current_approval_status_distribution"]["suspended"], 1)
        listings = result["current_platform_totals"]["food_listings"]
        self.assertEqual(listings["current_total_listings"], 3)
        self.assertEqual(listings["current_draft_listings"], 1)
        self.assertEqual(listings["missing_pickup_date_count"], 1)
        bookings = result["date_filtered_activity"]["bookings"]
        self.assertEqual(bookings["booking_count_in_range"], 6)
        self.assertEqual(bookings["completed_bookings_in_range"], 1)
        self.assertEqual(bookings["completed_booking_value_in_range"], Decimal("20.00"))
        self.assertEqual(result["date_filtered_activity"]["events"]["current_total_event_count"], 3)
        self.assertEqual(result["financial_analytics"]["combined_completed_transaction_value_in_creation_cohorts"], Decimal("520.00"))
        self.assertEqual(result["operational_indicators"]["open_reports_current"], 1)
        self.assertEqual(result["operational_indicators"]["admin_audit_entries_in_range"], 1)
        self.assertTrue(result["data_quality"]["synthetic_platform_records_used"] is False)
        serialized = str(result)
        self.assertNotIn("private.example", serialized)
        self.assertNotIn("never-return-this", serialized)
        self.assertNotIn("Private report text", serialized)
        after = (self.db.query(User).count(), self.db.query(FoodListing).count(),
            self.db.query(Booking).count(), self.db.query(InventoryMovement).count(),
            self.db.query(CampusEvent).count(), self.db.query(RestaurantQuotation).count())
        self.assertEqual(before, after)

    def test_event_quote_order_metrics_and_expected_not_actual_attendance(self):
        result = get_admin_events(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5),
            group_by="daily", now=self.NOW)
        self.assertEqual(result["events"]["current_total_event_count"], 3)
        self.assertEqual(result["events"]["total_expected_attendees_current_events"], 45)
        self.assertEqual(result["events"]["total_declared_event_budget_current_events"], Decimal("1600.00"))
        self.assertEqual(result["quotations"]["current_total"], 2)
        self.assertEqual(result["quotations"]["status_distribution_current"]["accepted"], 1)
        self.assertEqual(result["event_orders"]["completed_order_count_current"], 1)
        self.assertEqual(result["event_orders"]["completed_order_value_current"], Decimal("500.00"))
        self.assertTrue(result["data_quality"]["expected_attendees_are_not_actual_attendance"])

    def test_restaurant_breakdown_pagination_and_module7_metric_reuse(self):
        first = get_admin_restaurants(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5),
            limit=1, offset=0, now=self.NOW)
        second = get_admin_restaurants(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5),
            limit=1, offset=1, now=self.NOW)
        self.assertEqual(first["pagination"]["total_records"], 2)
        self.assertEqual(first["items"][0]["restaurant_name"], "Alpha Cafe")
        self.assertEqual(second["items"][0]["restaurant_name"], "Beta Cafe")
        waste = get_platform_waste_analytics(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5), now=self.NOW)
        self.assertEqual(first["items"][0]["food_rescue"]["food_rescue_rate"],
            waste["restaurant_breakdown"][0]["food_rescue_rate"])
        filtered = get_admin_restaurants(self.db, restaurant_id=self.r2.id,
            start_date=date(2026, 12, 5), end_date=date(2026, 12, 5), now=self.NOW)
        self.assertEqual(filtered["items"][0]["restaurant_id"], self.r2.id)
        self.assertEqual(filtered["items"][0]["food_rescue"]["listing_count"], 0)

    def test_trends_and_date_filtered_cohorts_are_labeled(self):
        result = get_admin_trends(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5),
            group_by="daily", now=self.NOW)
        self.assertTrue(result["trends"])
        self.assertEqual(result["trends"][0]["period_start"], date(2026, 12, 5))
        self.assertIn("booking_date", result["metric_time_bases"]["booking_creation"])
        self.assertTrue(result["data_quality"]["food_rescue_trends_reused_from_module_7"])
        for grouping, period_start in (("daily", date(2026, 12, 5)), ("weekly", date(2026, 11, 30)), ("monthly", date(2026, 12, 1))):
            chart = get_admin_trends(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5),
                group_by=grouping, now=self.NOW)
            self.assertEqual(chart["period"]["group_by"], grouping)
            self.assertEqual(chart["trends"][0]["period_start"], period_start)

    def test_date_filter_uses_kolkata_local_midnight_half_open_interval(self):
        before = User(full_name="Before", email="before-boundary@private.example", hashed_password="hash",
            role="student", created_at=datetime(2026, 12, 4, 18, 29, 59, tzinfo=timezone.utc))
        boundary = User(full_name="Boundary", email="at-boundary@private.example", hashed_password="hash",
            role="student", created_at=datetime(2026, 12, 4, 18, 30, 0, tzinfo=timezone.utc))
        self.db.add_all([before, boundary])
        self.db.commit()
        result = get_admin_overview(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5), now=self.NOW)
        self.assertEqual(result["date_filtered_activity"]["users"]["new_registrations_in_range"], 6)

    def test_empty_aggregates_return_zero_or_null_without_writes(self):
        self.db.query(AdminAuditLog).delete()
        self.db.query(IssueReport).delete()
        self.db.query(EventOrder).delete()
        self.db.query(RestaurantQuotation).delete()
        self.db.query(QuotationRequest).delete()
        self.db.query(CampusEvent).delete()
        self.db.query(Booking).delete()
        self.db.query(InventoryMovement).delete()
        self.db.query(FoodListing).delete()
        self.db.query(RestaurantProfile).delete()
        self.db.query(User).delete()
        self.db.commit()
        before = self.db.query(User).count()
        result = get_admin_overview(self.db, start_date=date(2026, 12, 5), end_date=date(2026, 12, 5), now=self.NOW)
        self.assertEqual(result["current_platform_totals"]["users"]["current_registered_users"], 0)
        self.assertEqual(result["food_rescue_analytics"]["listing_count"], 0)
        self.assertIsNone(result["food_rescue_analytics"]["food_rescue_rate"])
        self.assertEqual(self.db.query(User).count(), before)


if __name__ == "__main__":
    unittest.main()
