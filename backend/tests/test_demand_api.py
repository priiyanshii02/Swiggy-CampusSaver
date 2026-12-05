import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.ml.demand_forecasting import InsufficientDemandHistory
from app.ml.model_registry import ModelUnavailableError
from app.models import RestaurantProfile, User


class DemandApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.db = self.Session()
        self.owner = User(full_name="Restaurant Owner", email="owner-api@test.example", hashed_password="hash", role="restaurant_partner")
        self.other = User(full_name="Other Owner", email="other-api@test.example", hashed_password="hash", role="restaurant_partner")
        self.student = User(full_name="Student", email="student-api@test.example", hashed_password="hash", role="student")
        self.organizer = User(full_name="Organizer", email="organizer-api@test.example", hashed_password="hash", role="event_organizer")
        self.admin = User(full_name="Admin", email="admin-api@test.example", hashed_password="hash", role="admin")
        self.db.add_all([self.owner, self.other, self.student, self.organizer, self.admin])
        self.db.flush()
        self.restaurant = RestaurantProfile(owner_user_id=self.owner.id, restaurant_name="Cafe", address="Address", campus_location="North", contact_information="private", approval_status="approved")
        self.other_restaurant = RestaurantProfile(owner_user_id=self.other.id, restaurant_name="Other Cafe", address="Address", campus_location="South", contact_information="private", approval_status="approved")
        self.db.add_all([self.restaurant, self.other_restaurant])
        self.db.commit()
        self.current_user = self.owner

        def db_override():
            yield self.db

        app.dependency_overrides[get_db] = db_override
        app.dependency_overrides[get_current_user] = lambda: self.current_user
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_partner_cannot_access_other_restaurant(self):
        response = self.client.get("/ai/demand/forecast", params={"restaurant_id": self.other_restaurant.id, "start_date": "2099-01-01"})
        self.assertEqual(response.status_code, 403)

    def test_students_and_organizers_are_forbidden(self):
        for user in (self.student, self.organizer):
            with self.subTest(role=user.role):
                self.current_user = user
                response = self.client.get("/ai/demand/model-info", params={"restaurant_id": self.restaurant.id})
                self.assertEqual(response.status_code, 403)

    def test_admin_can_target_existing_restaurant_but_unknown_id_is_404(self):
        self.current_user = self.admin
        response = self.client.get("/ai/demand/model-info", params={"restaurant_id": 9999})
        self.assertEqual(response.status_code, 404)

    def test_missing_model_and_insufficient_history_have_meaningful_errors(self):
        with patch("app.routers.demand.forecast_demand", side_effect=ModelUnavailableError("train first")):
            response = self.client.get("/ai/demand/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "2099-01-01"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "train first")
        with patch("app.routers.demand.forecast_demand", side_effect=InsufficientDemandHistory("need more days")):
            response = self.client.get("/ai/demand/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "2099-01-01"})
        self.assertEqual(response.status_code, 409)

    def test_invalid_request_values_are_rejected(self):
        too_long = self.client.get("/ai/demand/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "2099-01-01", "horizon": 31})
        malformed = self.client.get("/ai/demand/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "not-a-date"})
        self.assertEqual(too_long.status_code, 422)
        self.assertEqual(malformed.status_code, 422)

    def test_model_info_unavailable_is_503(self):
        with patch("app.routers.demand.get_model_info", side_effect=ModelUnavailableError("no model")):
            response = self.client.get("/ai/demand/model-info", params={"restaurant_id": self.restaurant.id})
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
