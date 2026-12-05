import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.dependencies import get_current_user
from app.database.connection import Base, get_db
from app.main import app
from app.models import RestaurantProfile, User


class RestaurantProfileApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.partner = User(full_name="Partner", email="profile-partner@test.example", hashed_password="hash", role="restaurant_partner")
        self.student = User(full_name="Student", email="profile-student@test.example", hashed_password="hash", role="student")
        self.db.add_all([self.partner, self.student])
        self.db.flush()
        self.profile = RestaurantProfile(owner_user_id=self.partner.id, restaurant_name="Cafe", address="Private address", campus_location="North", contact_information="Private contact", approval_status="approved")
        self.db.add(self.profile)
        self.db.commit()
        self.current_user = self.partner
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.current_user
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_partner_gets_only_own_public_profile_fields(self):
        response = self.client.get("/api/restaurant/profile")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"restaurant_id": self.profile.id, "restaurant_name": "Cafe", "campus_location": "North", "approval_status": "approved"})

    def test_other_roles_are_forbidden(self):
        self.current_user = self.student
        self.assertEqual(self.client.get("/api/restaurant/profile").status_code, 403)


if __name__ == "__main__":
    unittest.main()
