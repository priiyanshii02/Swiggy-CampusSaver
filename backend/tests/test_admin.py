import unittest
from datetime import date, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.connection import Base
from app.models.admin_audit import AdminAuditLog
from app.models.booking import Booking
from app.models.event import CampusEvent
from app.models.listing import FoodListing
from app.models.report import IssueReport
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.routers.admin import (
    get_admin_audit_logs,
    get_admin_dashboard,
    get_admin_listings,
    get_admin_reports,
    get_admin_users,
    update_admin_listing_status,
    update_admin_report_status,
    update_admin_user_status,
)
from app.schemas.admin import (
    AdminListingStatusUpdate,
    AdminReportStatusUpdate,
    AdminStatusUpdate,
)


class AdminManagementRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.admin = self._user("admin@example.test", "admin")
        self.student = self._user("student@example.test", "student")
        self.partner = self._user(
            "partner@example.test",
            "restaurant_partner",
        )
        self.organizer = self._user(
            "organizer@example.test",
            "event_organizer",
        )
        self.restaurant = RestaurantProfile(
            owner_user_id=self.partner.id,
            restaurant_name="Campus Cafe",
            address="Main Road",
            campus_location="North",
            contact_information="555-0100",
            approval_status="approved",
        )
        self.db.add(self.restaurant)
        self.db.flush()
        self.listing = FoodListing(
            restaurant_id=self.restaurant.id,
            food_name="Vegetable Rice",
            description="Fresh meal",
            category="meals",
            available_quantity=5,
            regular_price=Decimal("100.00"),
            discounted_price=Decimal("60.00"),
            pickup_start_time=time(12, 0),
            pickup_end_time=time(13, 0),
            location="North",
            status="published",
        )
        self.db.add(self.listing)
        self.db.flush()
        self.event = CampusEvent(
            organizer_id=self.organizer.id,
            event_name="Food Fair",
            event_date=date.today() + timedelta(days=5),
            start_time=time(10, 0),
            end_time=time(12, 0),
            venue="Main Hall",
            campus_location="North",
            expected_attendees=100,
            food_requirements="Vegetarian meals",
            budget=Decimal("1000.00"),
            status="open",
        )
        self.db.add(self.event)
        self.db.flush()
        self.booking = Booking(
            student_id=self.student.id,
            listing_id=self.listing.id,
            quantity=2,
            unit_price=Decimal("60.00"),
            total_amount=Decimal("120.00"),
            status="pending",
        )
        self.db.add(self.booking)
        self.report = IssueReport(
            reported_by=self.student.id,
            related_listing_id=self.listing.id,
            related_event_id=self.event.id,
            description="Listing details need review",
            status="pending",
        )
        self.db.add(self.report)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _user(self, email, role):
        user = User(
            full_name=email.split("@")[0],
            email=email,
            hashed_password="test-hash",
            role=role,
            is_active=True,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def test_dashboard_and_filtered_paginated_users_use_database_records(self):
        dashboard = get_admin_dashboard(
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(dashboard["total_users"], 4)
        self.assertEqual(dashboard["total_students"], 1)
        self.assertEqual(dashboard["total_bookings"], 1)
        self.assertEqual(dashboard["pending_reports"], 1)

        users = get_admin_users(
            q="partner",
            role="restaurant_partner",
            account_status="active",
            page=1,
            page_size=10,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(users["pagination"]["total_records"], 1)
        self.assertEqual(users["items"][0]["id"], self.partner.id)

    def test_admin_cannot_lock_self_or_other_admins(self):
        with self.assertRaises(HTTPException) as self_lock:
            update_admin_user_status(
                AdminStatusUpdate(is_active=False),
                user_id=self.admin.id,
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(self_lock.exception.status_code, 409)

        with self.assertRaises(HTTPException) as protected_admin:
            update_admin_user_status(
                AdminStatusUpdate(is_active=False),
                user_id=self.admin.id,
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(protected_admin.exception.status_code, 409)

        result = update_admin_user_status(
            AdminStatusUpdate(is_active=False),
            user_id=self.student.id,
            current_user=self.admin,
            db=self.db,
        )
        self.assertFalse(result["is_active"])
        logs = get_admin_audit_logs(
            action_type="account_status_changed",
            target_entity=None,
            page=1,
            page_size=10,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(logs["pagination"]["total_records"], 1)

    def test_listing_moderation_and_report_resolution_create_audit_logs(self):
        listings = get_admin_listings(
            q="Vegetable",
            restaurant_id=self.restaurant.id,
            category="meals",
            listing_status="published",
            page=1,
            page_size=10,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(listings["pagination"]["total_records"], 1)

        moderated = update_admin_listing_status(
            AdminListingStatusUpdate(status="paused", reason="Review required"),
            listing_id=self.listing.id,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(moderated["status"], "paused")

        report = update_admin_report_status(
            AdminReportStatusUpdate(
                status="under_review",
                admin_notes="Reviewing listing evidence",
            ),
            report_id=self.report.id,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(report["status"], "under_review")
        resolved = update_admin_report_status(
            AdminReportStatusUpdate(
                status="resolved",
                admin_notes="Listing corrected",
            ),
            report_id=self.report.id,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(resolved["status"], "resolved")

        reports = get_admin_reports(
            report_status="resolved",
            page=1,
            page_size=10,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(reports["pagination"]["total_records"], 1)

        logs = get_admin_audit_logs(
            action_type=None,
            target_entity=None,
            page=1,
            page_size=10,
            current_user=self.admin,
            db=self.db,
        )
        self.assertGreaterEqual(logs["pagination"]["total_records"], 3)
        self.assertTrue(
            all(isinstance(log["action_type"], str) for log in logs["items"])
        )

    def test_terminal_report_status_cannot_transition_backward(self):
        resolved = update_admin_report_status(
            AdminReportStatusUpdate(status="resolved"),
            report_id=self.report.id,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(resolved["status"], "resolved")
        with self.assertRaises(HTTPException) as invalid:
            update_admin_report_status(
                AdminReportStatusUpdate(status="under_review"),
                report_id=self.report.id,
                current_user=self.admin,
                db=self.db,
            )
        self.assertEqual(invalid.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
