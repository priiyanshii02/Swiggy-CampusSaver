import unittest
from datetime import date, time, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import Base
from app.models.event import CampusEvent
from app.models.user import User
from app.routers.events import (
    create_event,
    delete_event,
    get_event,
    get_events,
    update_event,
    update_event_status,
)
from app.schemas.campus import (
    CampusEventCreate,
    CampusEventStatusUpdate,
    CampusEventUpdate,
)


class CampusEventRouteTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.organizer = self._create_user(
            "organizer@example.test",
            "event_organizer",
        )
        self.other_organizer = self._create_user(
            "other@example.test",
            "event_organizer",
        )
        self.student = self._create_user("student@example.test", "student")
        self.partner = self._create_user(
            "partner@example.test",
            "restaurant_partner",
        )
        self.admin = self._create_user("admin@example.test", "admin")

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

    def _payload(self, **overrides):
        values = {
            "event_name": "Campus Food Fair",
            "description": "A campus event",
            "event_date": date.today() + timedelta(days=5),
            "start_time": time(10, 0),
            "end_time": time(15, 0),
            "venue": "Main Hall",
            "campus_location": "North Campus",
            "expected_attendees": 120,
            "food_requirements": "Vegetarian lunch and snacks",
            "dietary_preferences": "Vegan options",
            "special_instructions": "Use compostable serviceware",
            "budget": Decimal("2500.00"),
        }
        values.update(overrides)
        return CampusEventCreate(**values)

    def _create_event(self, organizer=None, **overrides):
        return create_event(
            self._payload(**overrides),
            current_user=organizer or self.organizer,
            db=self.db,
        )

    def test_create_update_retrieve_filter_and_soft_cancel(self):
        event = self._create_event()
        self.assertEqual(event.organizer_id, self.organizer.id)
        self.assertEqual(event.status, "draft")

        listed = get_events(
            q="food fair",
            event_status=None,
            current_user=self.organizer,
            db=self.db,
        )
        self.assertEqual([item.id for item in listed], [event.id])
        self.assertEqual(
            get_events(
                q=None,
                event_status=None,
                current_user=self.other_organizer,
                db=self.db,
            ),
            [],
        )
        self.assertEqual(
            get_event(
                event.id,
                current_user=self.organizer,
                db=self.db,
            ).id,
            event.id,
        )

        updated = update_event(
            CampusEventUpdate(
                **self._payload(
                    event_name="Spring Food Fair",
                    expected_attendees=150,
                ).model_dump()
            ),
            event_id=event.id,
            current_user=self.organizer,
            db=self.db,
        )
        self.assertEqual(updated.event_name, "Spring Food Fair")
        self.assertEqual(updated.expected_attendees, 150)

        opened = update_event_status(
            CampusEventStatusUpdate(status="open"),
            event_id=event.id,
            current_user=self.organizer,
            db=self.db,
        )
        self.assertEqual(opened.status, "open")
        cancelled = delete_event(
            event_id=event.id,
            current_user=self.organizer,
            db=self.db,
        )
        self.assertEqual(cancelled.status, "cancelled")
        self.assertEqual(self.db.query(CampusEvent).count(), 1)

    def test_valid_status_flow_and_invalid_transitions(self):
        event = self._create_event()
        for expected_status in ("open", "confirmed", "completed"):
            event = update_event_status(
                CampusEventStatusUpdate(status=expected_status),
                event_id=event.id,
                current_user=self.organizer,
                db=self.db,
            )
            self.assertEqual(event.status, expected_status)

        with self.assertRaises(HTTPException) as terminal:
            delete_event(
                event_id=event.id,
                current_user=self.organizer,
                db=self.db,
            )
        self.assertEqual(terminal.exception.status_code, 409)

        with self.assertRaises(HTTPException) as skipped:
            update_event_status(
                CampusEventStatusUpdate(status="draft"),
                event_id=event.id,
                current_user=self.organizer,
                db=self.db,
            )
        self.assertEqual(skipped.exception.status_code, 409)

    def test_organizer_ownership_and_admin_access(self):
        event = self._create_event()
        with self.assertRaises(HTTPException) as hidden:
            get_event(
                event.id,
                current_user=self.other_organizer,
                db=self.db,
            )
        self.assertEqual(hidden.exception.status_code, 404)

        with self.assertRaises(HTTPException) as update_hidden:
            update_event(
                CampusEventUpdate(**self._payload().model_dump()),
                event_id=event.id,
                current_user=self.other_organizer,
                db=self.db,
            )
        self.assertEqual(update_hidden.exception.status_code, 404)

        admin_event = get_event(
            event.id,
            current_user=self.admin,
            db=self.db,
        )
        self.assertEqual(admin_event.id, event.id)
        self.assertEqual(
            [item.id for item in get_events(
                q=None,
                event_status=None,
                current_user=self.admin,
                db=self.db,
            )],
            [event.id],
        )

    def test_only_event_organizers_can_create_and_manage_events(self):
        for user in (self.student, self.partner):
            with self.subTest(role=user.role):
                with self.assertRaises(HTTPException) as forbidden:
                    require_role(UserRole.EVENT_ORGANIZER)(user)
                self.assertEqual(forbidden.exception.status_code, 403)

        event = self._create_event()
        with self.assertRaises(HTTPException) as forbidden:
            require_role(
                UserRole.EVENT_ORGANIZER,
                UserRole.ADMIN,
            )(self.student)
        self.assertEqual(forbidden.exception.status_code, 403)
        self.assertIsNotNone(event)

    def test_invalid_dates_times_attendees_budget_and_required_fields(self):
        with self.assertRaises(ValidationError):
            self._payload(event_date=date.today() - timedelta(days=1))
        with self.assertRaises(ValidationError):
            self._payload(end_time=time(10, 0))
        with self.assertRaises(ValidationError):
            self._payload(start_time=time(10, 0, tzinfo=timezone.utc))
        with self.assertRaises(ValidationError):
            self._payload(expected_attendees=0)
        with self.assertRaises(ValidationError):
            self._payload(budget=Decimal("-1.00"))
        with self.assertRaises(ValidationError):
            self._payload(food_requirements="   ")


if __name__ == "__main__":
    unittest.main()
