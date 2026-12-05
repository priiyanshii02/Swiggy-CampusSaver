from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Date,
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


class FoodListing(Base):
    __tablename__ = "food_listings"
    __table_args__ = (
        CheckConstraint(
            "available_quantity >= 0",
            name="ck_food_listings_available_quantity_nonnegative"
        ),
        CheckConstraint(
            "length(trim(food_name)) > 0",
            name="ck_food_listings_food_name_nonempty"
        ),
        CheckConstraint(
            "length(trim(category)) > 0",
            name="ck_food_listings_category_nonempty"
        ),
        CheckConstraint(
            "length(trim(location)) > 0",
            name="ck_food_listings_location_nonempty"
        ),
        CheckConstraint(
            "regular_price >= 0 AND discounted_price >= 0 "
            "AND discounted_price <= regular_price",
            name="ck_food_listings_prices"
        ),
        CheckConstraint(
            "pickup_start_time < pickup_end_time",
            name="ck_food_listings_pickup_window"
        ),
        CheckConstraint(
            "status IN ('draft', 'published', 'paused', 'removed', "
            "'available', 'sold_out', 'expired', 'cancelled')",
            name="ck_food_listings_status"
        ),
    )

    id = Column(Integer, primary_key=True)
    restaurant_id = Column(
        Integer,
        ForeignKey("restaurant_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    food_name = Column(String(150), nullable=False)
    description = Column(Text)
    image_url = Column(String(2048), nullable=True)
    category = Column(String(80), nullable=False, index=True)
    available_quantity = Column(Integer, nullable=False)
    regular_price = Column(Numeric(10, 2), nullable=False)
    discounted_price = Column(Numeric(10, 2), nullable=False)
    pickup_date = Column(Date, nullable=True, index=True)
    pickup_start_time = Column(Time, nullable=False)
    pickup_end_time = Column(Time, nullable=False)
    location = Column(String(255), nullable=False, index=True)
    food_safety_information = Column(Text)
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
        onupdate=func.now()
    )

    restaurant = relationship("RestaurantProfile", back_populates="listings")
    bookings = relationship("Booking", back_populates="listing")
