from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_bookings_quantity_positive"),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_bookings_total_amount_nonnegative"
        ),
        CheckConstraint(
            "unit_price IS NULL OR unit_price >= 0",
            name="ck_bookings_unit_price_nonnegative",
        ),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'ready_for_pickup', "
            "'completed', 'cancelled', 'no_show')",
            name="ck_bookings_status"
        ),
    )

    id = Column(Integer, primary_key=True)
    student_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    listing_id = Column(
        Integer,
        ForeignKey("food_listings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=True)
    total_amount = Column(Numeric(10, 2), nullable=False)
    status = Column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
        index=True
    )
    booking_date = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )
    pickup_information = Column(Text)

    student = relationship("User", back_populates="bookings")
    listing = relationship("FoodListing", back_populates="bookings")
