import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.ml.model_registry import ModelUnavailableError
from app.models import RestaurantProfile, User
from app.ml.surplus_prediction import InsufficientSurplusHistory


class SurplusApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.owner = User(full_name="Owner", email="surplus-owner@test.example", hashed_password="hash", role="restaurant_partner")
        self.other = User(full_name="Other", email="surplus-other@test.example", hashed_password="hash", role="restaurant_partner")
        self.student = User(full_name="Student", email="surplus-student@test.example", hashed_password="hash", role="student")
        self.organizer = User(full_name="Organizer", email="surplus-organizer@test.example", hashed_password="hash", role="event_organizer")
        self.admin = User(full_name="Admin", email="surplus-admin@test.example", hashed_password="hash", role="admin")
        self.db.add_all([self.owner, self.other, self.student, self.organizer, self.admin])
        self.db.flush()
        self.restaurant = RestaurantProfile(owner_user_id=self.owner.id, restaurant_name="Cafe", address="Addr", campus_location="North", contact_information="private", approval_status="approved")
        self.other_restaurant = RestaurantProfile(owner_user_id=self.other.id, restaurant_name="Other", address="Addr", campus_location="South", contact_information="private", approval_status="approved")
        self.db.add_all([self.restaurant, self.other_restaurant])
        self.db.commit()
        self.current = self.owner
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_ownership_admin_and_role_access(self):
        denied = self.client.get("/ai/surplus/model-info", params={"restaurant_id": self.other_restaurant.id})
        self.assertEqual(denied.status_code, 403)
        for user in (self.student, self.organizer):
            self.current = user
            self.assertEqual(self.client.get("/ai/surplus/model-info", params={"restaurant_id": self.restaurant.id}).status_code, 403)
        self.current = self.admin
        info = {"model_version": "surplus-forecast-v1", "model_type": "historical_mean", "training_timestamp": "2026-01-01T00:00:00Z",
                "dataset_source": "synthetic", "demonstration_only": True, "training_date_range": {"start": "2025-01-01", "end": "2025-02-01"},
                "testing_date_range": {"start": "2025-02-02", "end": "2025-02-10"}, "training_sample_count": 50, "testing_sample_count": 10,
                "feature_names": [], "comparison_metrics": {}, "selected_metrics": {}, "evaluation_scope": "recursive", "target_semantics": "listed supply"}
        with patch("app.routers.surplus.get_surplus_model_info", return_value=info):
            self.assertEqual(self.client.get("/ai/surplus/model-info", params={"restaurant_id": self.restaurant.id}).status_code, 200)

    def test_invalid_requests_missing_model_and_insufficient_history(self):
        self.assertEqual(self.client.get("/ai/surplus/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "2099-01-01", "horizon": 31}).status_code, 422)
        with patch("app.routers.surplus.forecast_surplus", side_effect=ModelUnavailableError("train first")):
            self.assertEqual(self.client.get("/ai/surplus/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "2099-01-01"}).status_code, 503)
        with patch("app.routers.surplus.forecast_surplus", side_effect=InsufficientSurplusHistory("need seven days")):
            self.assertEqual(self.client.get("/ai/surplus/forecast", params={"restaurant_id": self.restaurant.id, "start_date": "2099-01-01"}).status_code, 409)


if __name__ == "__main__":
    unittest.main()
