import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.models import CampusEvent, RestaurantProfile, User
from app.models.quotation import RestaurantQuotation
from app.models.quotation_request import QuotationRequest
from app.services.pickup_schedule import LOCAL_TZ


class EventMatchingApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.organizer = User(full_name="Organizer", email="matching-organizer@test.example", hashed_password="hash", role="event_organizer")
        self.other = User(full_name="Other", email="matching-other@test.example", hashed_password="hash", role="event_organizer")
        self.partner = User(full_name="Partner", email="matching-partner@test.example", hashed_password="hash", role="restaurant_partner")
        self.student = User(full_name="Student", email="matching-student@test.example", hashed_password="hash", role="student")
        self.db.add_all([self.organizer, self.other, self.partner, self.student])
        self.db.flush()
        self.restaurant = RestaurantProfile(owner_user_id=self.partner.id, restaurant_name="Campus Cafe", description="Vegetarian rice meals", address="Address", campus_location="North Campus", contact_information="private", approval_status="approved")
        self.db.add(self.restaurant)
        self.db.flush()
        self.event = CampusEvent(organizer_id=self.organizer.id, event_name="Vegetarian lunch", description="Rice meal", event_date=date.today() + timedelta(days=3), start_time=time(12), end_time=time(14), venue="Hall", campus_location="North Campus", expected_attendees=20, food_requirements="vegetarian rice", dietary_preferences="vegetarian", budget=Decimal("1000"), status="open")
        self.db.add(self.event)
        self.db.commit()
        self.current = self.organizer
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_owned_event_returns_advisory_candidate_and_does_not_mutate_data(self):
        before = (self.db.query(CampusEvent).count(), self.db.query(RestaurantProfile).count())
        response = self.client.get(f"/ai/events/{self.event.id}/restaurant-matches")
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["returned"], 1)
        match = payload["matches"][0]
        self.assertEqual(match["restaurant_id"], self.restaurant.id)
        self.assertIsNotNone(match["matching_score"])
        self.assertTrue(match["advisory_only"])
        self.assertFalse(match["food_safety_or_dietary_capability_verified"])
        self.assertEqual(match["budget_compatibility_status"], "unknown")
        self.assertEqual(match["capacity_evidence_status"], "unknown")
        self.assertEqual(match["current_event_quotations"], [])
        after = (self.db.query(CampusEvent).count(), self.db.query(RestaurantProfile).count())
        self.assertEqual(before, after)

    def test_ownership_role_and_candidate_filters(self):
        path = f"/ai/events/{self.event.id}/restaurant-matches"
        self.current = self.other
        self.assertEqual(self.client.get(path).status_code, 404)
        self.current = self.student
        self.assertEqual(self.client.get(path).status_code, 403)
        self.current = self.organizer
        self.assertEqual(self.client.get(path + "?restaurant_id=999").json()["returned"], 0)
        self.assertEqual(self.client.get(path + "?limit=0").status_code, 422)

    def test_matching_current_event_quote_supplies_budget_and_capacity_evidence(self):
        request = QuotationRequest(event_id=self.event.id, organizer_id=self.organizer.id,
            restaurant_id=self.restaurant.id, food_requirements="vegetarian rice",
            required_quantities={"lunch": 20}, number_of_attendees=20,
            fulfillment_type="delivery", fulfillment_details="Campus hall",
            event_date=self.event.event_date, start_time=self.event.start_time,
            end_time=self.event.end_time, venue=self.event.venue,
            campus_location=self.event.campus_location, budget=Decimal("1000"), status="submitted")
        self.db.add(request)
        self.db.flush()
        quote = RestaurantQuotation(request_id=request.id, event_id=self.event.id,
            restaurant_id=self.restaurant.id, quoted_amount=Decimal("400"),
            food_details="Vegetarian rice lunch", quantity_offered=20,
            pricing_unit="per_person", price_per_unit=Decimal("20"),
            additional_charges=Decimal("0"), valid_until=datetime.now(LOCAL_TZ) + timedelta(days=1),
            status="submitted")
        self.db.add(quote)
        self.db.commit()
        response = self.client.get(f"/ai/events/{self.event.id}/restaurant-matches")
        self.assertEqual(response.status_code, 200, response.text)
        match = response.json()["matches"][0]
        self.assertEqual(match["budget_compatibility_status"], "within_budget")
        self.assertEqual(match["capacity_evidence_status"], "current_event_offer")
        self.assertEqual(match["capacity_evidence_quantity"], 20)
        self.assertEqual(match["current_event_quotations"][0]["quotation_id"], quote.id)

    def test_closed_or_expired_event_is_rejected(self):
        path = f"/ai/events/{self.event.id}/restaurant-matches"
        self.event.status = "draft"
        self.db.commit()
        self.assertEqual(self.client.get(path).status_code, 409)
        self.event.status = "open"
        self.event.event_date = date.today() - timedelta(days=1)
        self.db.commit()
        self.assertEqual(self.client.get(path).status_code, 409)


if __name__ == "__main__":
    unittest.main()
