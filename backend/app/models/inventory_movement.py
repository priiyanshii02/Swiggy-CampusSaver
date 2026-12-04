from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.sql import func

from app.database.connection import Base


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        CheckConstraint(
            "movement_type IN ('initial_stock', 'booking_reserved', "
            "'booking_cancelled', 'manual_adjustment')",
            name="ck_inventory_movements_type",
        ),
        CheckConstraint(
            "quantity_change = new_quantity - previous_quantity",
            name="ck_inventory_movements_quantity_change",
        ),
        CheckConstraint(
            "previous_quantity >= 0 AND new_quantity >= 0",
            name="ck_inventory_movements_quantities_nonnegative",
        ),
        CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_inventory_movements_reason_nonempty",
        ),
        UniqueConstraint(
            "booking_id",
            "movement_type",
            name="uq_inventory_movements_booking_type",
        ),
        Index(
            "ix_inventory_movements_listing_created",
            "listing_id",
            "created_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    listing_id = Column(
        Integer,
        ForeignKey("food_listings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    booking_id = Column(
        Integer,
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    movement_type = Column(String(30), nullable=False)
    quantity_change = Column(Integer, nullable=False)
    previous_quantity = Column(Integer, nullable=False)
    new_quantity = Column(Integer, nullable=False)
    reason = Column(Text, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
