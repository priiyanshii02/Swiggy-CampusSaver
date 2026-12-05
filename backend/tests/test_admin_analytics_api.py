import unittest
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.models import RestaurantProfile, User


class AdminAnalyticsApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.admin = self._user("admin", "admin")
        self.partner = self._user("partner", "restaurant_partner")
        self.student = self._user("student", "student")
        self.organizer = self._user("organizer", "event_organizer")
        self.restaurant = RestaurantProfile(owner_user_id=self.partner.id, restaurant_name="Cafe", address="Address",
            campus_location="North", contact_information="private", approval_status="pending")
        self.db.add(self.restaurant)
        self.db.commit()
        self.current = self.admin
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _user(self, name, role):
        user = User(full_name=name, email=f"{name}@private.example", hashed_password="secret-hash", role=role)
        self.db.add(user)
        self.db.flush()
        return user

    def test_all_five_endpoints_are_admin_only(self):
        day = date.today().isoformat()
        paths = [
            f"/ai/analytics/admin/overview?start_date={day}&end_date={day}",
            f"/ai/analytics/admin/trends?start_date={day}&end_date={day}&group_by=weekly",
            f"/ai/analytics/admin/restaurants?start_date={day}&end_date={day}&limit=10&offset=0",
            f"/ai/analytics/admin/events?start_date={day}&end_date={day}&group_by=monthly",
            "/ai/analytics/admin/models",
        ]
        responses = [self.client.get(path) for path in paths]
        self.assertEqual([response.status_code for response in responses], [200] * 5,
            [response.text for response in responses])
        for user in (self.partner, self.student, self.organizer):
            self.current = user
            for path in paths:
                self.assertEqual(self.client.get(path).status_code, 403, path)

    def test_overview_is_aggregate_and_models_are_source_separated(self):
        with patch("app.ml.model_registry.load_artifact", side_effect=AssertionError("artifact must not be loaded")), \
             patch("app.ml.model_registry.load_surplus_artifact", side_effect=AssertionError("artifact must not be loaded")):
            overview = self.client.get("/ai/analytics/admin/overview")
            models = self.client.get("/ai/analytics/admin/models")
        self.assertEqual(overview.status_code, 200, overview.text)
        self.assertEqual(models.status_code, 200, models.text)
        body = str(overview.json())
        self.assertNotIn("@private.example", body)
        self.assertNotIn("secret-hash", body)
        synthetic_demand = next(item for item in models.json()["models"]
            if item["model_name"] == "demand_forecasting" and item["dataset_source"] == "synthetic")
        actual_demand = next(item for item in models.json()["models"]
            if item["model_name"] == "demand_forecasting" and item["dataset_source"] == "actual")
        self.assertTrue(synthetic_demand["demonstration_only"])
        self.assertNotEqual(actual_demand["dataset_source"], synthetic_demand["dataset_source"])
        self.assertFalse(models.json()["training_performed"])

    def test_validation_pagination_and_restaurant_filter(self):
        self.assertEqual(self.client.get("/ai/analytics/admin/trends?group_by=yearly").status_code, 422)
        self.assertEqual(self.client.get("/ai/analytics/admin/overview?start_date=2026-12-06&end_date=2026-12-05").status_code, 422)
        self.assertEqual(self.client.get("/ai/analytics/admin/restaurants?limit=0").status_code, 422)
        self.assertEqual(self.client.get("/ai/analytics/admin/restaurants?restaurant_id=99999").status_code, 404)
        filtered = self.client.get(f"/ai/analytics/admin/restaurants?restaurant_id={self.restaurant.id}")
        self.assertEqual(filtered.status_code, 200, filtered.text)
        self.assertEqual(filtered.json()["pagination"]["total_records"], 1)
        events = self.client.get("/ai/analytics/admin/events?restaurant_id=99999")
        self.assertEqual(events.status_code, 404)

    def test_unauthenticated_access_is_rejected(self):
        app.dependency_overrides.pop(get_current_user)
        response = self.client.get("/ai/analytics/admin/overview")
        self.assertIn(response.status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
