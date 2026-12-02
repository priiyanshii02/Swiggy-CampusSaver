
from app.database.connection import SessionLocal
from app.models.user import User
from app.core.security import hash_password


db = SessionLocal()

try:
    email = input("Enter Admin Email: ")
    full_name = input("Enter Admin Name: ")
    password = input("Enter Admin Password: ")

    existing_admin = db.query(User).filter(
        User.email == email
    ).first()

    if existing_admin:
        print("A user with this email already exists.")
    else:
        admin = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role="admin"
        )

        db.add(admin)
        db.commit()

        print("Admin account created successfully!")

except Exception as e:
    db.rollback()
    print("Error:", e)

finally:
    db.close()
