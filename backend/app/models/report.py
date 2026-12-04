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


class IssueReport(Base):
    __tablename__ = "issue_reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'under_review', 'resolved', 'rejected')",
            name="ck_issue_reports_status"
        ),
    )

    id = Column(Integer, primary_key=True)
    reported_by = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    related_listing_id = Column(
        Integer,
        ForeignKey("food_listings.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    related_booking_id = Column(
        Integer,
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    related_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    related_event_id = Column(
        Integer,
        ForeignKey("campus_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    description = Column(Text, nullable=False)
    admin_notes = Column(Text)
    status = Column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        index=True
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    reporter = relationship(
        "User",
        back_populates="reports",
        foreign_keys=[reported_by]
    )
    reported_user = relationship(
        "User",
        back_populates="reported_issues",
        foreign_keys=[related_user_id]
    )
    related_listing = relationship("FoodListing")
    related_booking = relationship("Booking")
    related_event = relationship("CampusEvent")
