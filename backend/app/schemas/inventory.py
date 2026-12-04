from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InventorySummary(BaseModel):
    listing_id: int
    food_name: str
    listing_status: str
    total_quantity: int
    available_quantity: int
    reserved_quantity: int
    sold_out: bool


class InventoryAdjustment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    available_quantity: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("A reason is required")
        return cleaned


class InventoryMovementResponse(BaseModel):
    id: int
    listing_id: int
    booking_id: int | None
    movement_type: Literal[
        "initial_stock",
        "booking_reserved",
        "booking_cancelled",
        "manual_adjustment",
    ]
    quantity_change: int
    previous_quantity: int
    new_quantity: int
    reason: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
