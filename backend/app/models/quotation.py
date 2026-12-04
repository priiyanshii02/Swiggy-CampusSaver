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


class RestaurantQuotation(Base):
    __tablename__ = "restaurant_quotations"
    __table_args__ = (
        CheckConstraint(
            "quoted_amount >= 0",
            name="ck_restaurant_quotations_amount_nonnegative"
        ),
        CheckConstraint(
            "status IN ('submitted', 'under_review', 'accepted', 'rejected', "
            "'withdrawn', 'expired')",
            name="ck_restaurant_quotations_status"
        ),
        CheckConstraint(
            "quantity_offered IS NULL OR quantity_offered > 0",
            name="ck_restaurant_quotations_quantity_positive",
        ),
        CheckConstraint(
            "price_per_unit IS NULL OR price_per_unit >= 0",
            name="ck_restaurant_quotations_unit_price_nonnegative",
        ),
        CheckConstraint(
            "additional_charges >= 0",
            name="ck_restaurant_quotations_charges_nonnegative",
        ),
        CheckConstraint(
            "pricing_unit IS NULL OR pricing_unit IN ('per_person', 'per_item')",
            name="ck_restaurant_quotations_pricing_unit",
        ),
    )

    id = Column(Integer, primary_key=True)
    request_id = Column(
        Integer,
        ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
        index=True,
    )
    event_id = Column(
        Integer,
        ForeignKey("campus_events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    restaurant_id = Column(
        Integer,
        ForeignKey("restaurant_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    quoted_amount = Column(Numeric(10, 2), nullable=False)
    food_details = Column(Text, nullable=False)
    menu_description = Column(Text)
    quantity_offered = Column(Integer)
    pricing_unit = Column(String(20))
    price_per_unit = Column(Numeric(10, 2))
    additional_charges = Column(
        Numeric(10, 2),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    preparation_delivery_details = Column(Text)
    terms_and_conditions = Column(Text)
    valid_until = Column(DateTime(timezone=True))
    status = Column(
        String(20),
        nullable=False,
        default="submitted",
        server_default=text("'submitted'"),
        index=True
    )
    submission_date = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )

    event = relationship("CampusEvent", back_populates="quotations")
    request = relationship("QuotationRequest", back_populates="quotation")
    event_order = relationship(
        "EventOrder",
        back_populates="accepted_quotation",
        uselist=False,
        foreign_keys="EventOrder.accepted_quotation_id",
    )
    restaurant = relationship(
        "RestaurantProfile",
        back_populates="quotations"
    )
