from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    Time,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class QuotationRequest(Base):
    __tablename__ = "quotation_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'submitted', 'under_review', 'accepted', "
            "'rejected', 'withdrawn', 'expired')",
            name="ck_quotation_requests_status",
        ),
        CheckConstraint(
            "number_of_attendees > 0",
            name="ck_quotation_requests_attendees_positive",
        ),
        CheckConstraint(
            "budget >= 0",
            name="ck_quotation_requests_budget_nonnegative",
        ),
        CheckConstraint(
            "fulfillment_type IN ('delivery', 'pickup')",
            name="ck_quotation_requests_fulfillment_type",
        ),
        CheckConstraint(
            "length(trim(food_requirements)) > 0",
            name="ck_quotation_requests_requirements_nonempty",
        ),
        CheckConstraint(
            "length(trim(fulfillment_details)) > 0",
            name="ck_quotation_requests_fulfillment_details_nonempty",
        ),
    )

    id = Column(Integer, primary_key=True)
    event_id = Column(
        Integer,
        ForeignKey("campus_events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    organizer_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    restaurant_id = Column(
        Integer,
        ForeignKey("restaurant_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    food_requirements = Column(Text, nullable=False)
    required_quantities = Column(JSON, nullable=False)
    number_of_attendees = Column(Integer, nullable=False)
    dietary_preferences = Column(Text)
    fulfillment_type = Column(String(20), nullable=False)
    fulfillment_details = Column(Text, nullable=False)
    event_date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    venue = Column(String(255), nullable=False)
    campus_location = Column(String(150), nullable=False)
    budget = Column(Numeric(10, 2), nullable=False)
    additional_instructions = Column(Text)
    status = Column(
        String(20),
        nullable=False,
        default="requested",
        server_default=text("'requested'"),
        index=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    event = relationship("CampusEvent", back_populates="quotation_requests")
    organizer = relationship("User", back_populates="quotation_requests")
    restaurant = relationship(
        "RestaurantProfile",
        back_populates="quotation_requests",
    )
    quotation = relationship(
        "RestaurantQuotation",
        back_populates="request",
        uselist=False,
    )
    event_order = relationship(
        "EventOrder",
        back_populates="quotation_request",
        uselist=False,
    )
