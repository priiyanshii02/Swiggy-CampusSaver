from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class CampusEvent(Base):
    __tablename__ = "campus_events"
    __table_args__ = (
        CheckConstraint(
            "expected_attendees >= 0",
            name="ck_campus_events_attendees_nonnegative"
        ),
        CheckConstraint("budget >= 0", name="ck_campus_events_budget_nonnegative"),
        CheckConstraint(
            "status IN ('draft', 'open', 'confirmed', 'completed', 'cancelled')",
            name="ck_campus_events_status"
        ),
        CheckConstraint(
            "start_time < end_time",
            name="ck_campus_events_time_window",
        ),
        CheckConstraint(
            "length(trim(event_name)) > 0",
            name="ck_campus_events_name_nonempty",
        ),
        CheckConstraint(
            "length(trim(venue)) > 0",
            name="ck_campus_events_venue_nonempty",
        ),
        CheckConstraint(
            "length(trim(campus_location)) > 0",
            name="ck_campus_events_location_nonempty",
        ),
        CheckConstraint(
            "length(trim(food_requirements)) > 0",
            name="ck_campus_events_food_requirements_nonempty",
        ),
    )

    id = Column(Integer, primary_key=True)
    organizer_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    event_name = Column(String(150), nullable=False)
    description = Column(Text)
    event_date = Column(Date, nullable=False, index=True)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    venue = Column(String(255), nullable=False)
    campus_location = Column(String(150), nullable=False)
    expected_attendees = Column(Integer, nullable=False)
    food_requirements = Column(Text, nullable=False)
    dietary_preferences = Column(Text)
    special_instructions = Column(Text)
    budget = Column(Numeric(10, 2), nullable=False)
    status = Column(
        String(20),
        nullable=False,
        default="draft",
        server_default=text("'draft'"),
        index=True
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    organizer = relationship("User", back_populates="events")
    quotations = relationship("RestaurantQuotation", back_populates="event")
    quotation_requests = relationship(
        "QuotationRequest",
        back_populates="event",
    )
    event_order = relationship(
        "EventOrder",
        back_populates="event",
        uselist=False,
    )
