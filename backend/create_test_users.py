from getpass import getpass
from app.database.connection import SessionLocal
from app.models.user import User
from app.core.security import hash_password


db = SessionLocal()

test_users = [
    {
        "full_name": "Test Restaurant",
        "email": "restaurant@test.com",
        "role": "restaurant_partner"
    },
    {
        "full_name": "Test Event Organizer",
        "email": "organizer@test.com",
        "role": "event_organizer"
    }
]

TEST_PASSWORD = getpass("Enter password for test accounts: ")

try:
    for user_data in test_users:
        existing_user = db.query(User).filter(
            User.email == user_data["email"]
        ).first()

        if existing_user:
            print(f"{user_data['role']} account already exists.")
            continue

        new_user = User(
            full_name=user_data["full_name"],
            email=user_data["email"],
            hashed_password=hash_password(TEST_PASSWORD),
            role=user_data["role"]
        )

        db.add(new_user)

    db.commit()
    print("Test user creation process completed.")

except Exception as e:
    db.rollback()
    print("Error:", e)

finally:
    db.close()
