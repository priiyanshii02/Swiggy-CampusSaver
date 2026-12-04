from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class EventOrder(Base):
    __tablename__ = "event_orders"
    __table_args__ = (
        CheckConstraint(
            "total_amount >= 0",
            name="ck_event_orders_amount_nonnegative",
        ),
        CheckConstraint(
            "status IN ('confirmed', 'preparing', 'ready', 'completed', "
            "'cancelled')",
            name="ck_event_orders_status",
        ),
    )

    id = Column(Integer, primary_key=True)
    event_id = Column(
        Integer,
        ForeignKey("campus_events.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    request_id = Column(
        Integer,
        ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
        index=True,
    )
    accepted_quotation_id = Column(
        Integer,
        ForeignKey("restaurant_quotations.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    restaurant_id = Column(
        Integer,
        ForeignKey("restaurant_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    total_amount = Column(Numeric(10, 2), nullable=False)
    status = Column(
        String(20),
        nullable=False,
        default="confirmed",
        server_default=text("'confirmed'"),
        index=True,
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    event = relationship("CampusEvent", back_populates="event_order")
    quotation_request = relationship(
        "QuotationRequest",
        back_populates="event_order",
    )
    accepted_quotation = relationship(
        "RestaurantQuotation",
        back_populates="event_order",
        foreign_keys=[accepted_quotation_id],
    )
    restaurant = relationship("RestaurantProfile")
