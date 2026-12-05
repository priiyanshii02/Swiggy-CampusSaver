from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class StudentBookingResponse(BaseModel):
    id: int
    student_id: int
    listing_id: int
    quantity: int
    unit_price: Decimal | None
    total_amount: Decimal
    status: Literal[
        "pending",
        "confirmed",
        "ready_for_pickup",
        "completed",
        "cancelled",
        "no_show",
    ]
    booking_date: datetime
    pickup_information: str | None
    food_name: str
    image_url: str | None
    restaurant_name: str
    category: str
    pickup_location: str
    pickup_start_time: time
    pickup_end_time: time
    pickup_date: date | None = None


class StudentOrderResponse(BaseModel):
    id: int
    listing_id: int
    quantity: int
    unit_price: Decimal | None
    total_amount: Decimal
    status: Literal[
        "pending",
        "confirmed",
        "ready_for_pickup",
        "completed",
        "cancelled",
        "no_show",
    ]
    booking_date: datetime
    pickup_information: str | None
    food_name: str
    image_url: str | None
    restaurant_name: str
    category: str
    pickup_location: str
    pickup_start_time: time
    pickup_end_time: time
    pickup_date: date | None = None
    student_name: str | None = None


class RestaurantOrderStatusUpdate(BaseModel):
    status: Literal["confirmed", "ready_for_pickup", "completed"]
