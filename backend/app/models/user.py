
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    String,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('student', 'restaurant_partner', "
            "'event_organizer', 'admin')",
            name="ck_users_role"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    phone = Column(String(15), unique=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False)
    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=func.true()
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    restaurant_profile = relationship(
        "RestaurantProfile",
        back_populates="owner",
        uselist=False
    )
    bookings = relationship("Booking", back_populates="student")
    events = relationship("CampusEvent", back_populates="organizer")
    quotation_requests = relationship(
        "QuotationRequest",
        back_populates="organizer",
    )
    reports = relationship(
        "IssueReport",
        back_populates="reporter",
        foreign_keys="IssueReport.reported_by"
    )
    reported_issues = relationship(
        "IssueReport",
        back_populates="reported_user",
        foreign_keys="IssueReport.related_user_id"
    )
