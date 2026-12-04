from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class RestaurantProfile(Base):
    __tablename__ = "restaurant_profiles"
    __table_args__ = (
        CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected', 'suspended')",
            name="ck_restaurant_profiles_approval_status"
        ),
    )

    id = Column(Integer, primary_key=True)
    owner_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True
    )
    restaurant_name = Column(String(150), nullable=False)
    description = Column(Text)
    address = Column(String(255), nullable=False)
    campus_location = Column(String(150), nullable=False, index=True)
    contact_information = Column(String(255), nullable=False)
    approval_status = Column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'")
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    owner = relationship("User", back_populates="restaurant_profile")
    listings = relationship("FoodListing", back_populates="restaurant")
    quotations = relationship(
        "RestaurantQuotation",
        back_populates="restaurant"
    )
    quotation_requests = relationship(
        "QuotationRequest",
        back_populates="restaurant",
    )
