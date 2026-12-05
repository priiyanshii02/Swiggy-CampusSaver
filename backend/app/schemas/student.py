from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class StudentFoodListingResponse(BaseModel):
    id: int
    food_name: str
    description: str | None
    image_url: str | None
    category: str
    available_quantity: int
    regular_price: Decimal
    discounted_price: Decimal
    pickup_date: date | None
    pickup_start_time: time
    pickup_end_time: time
    location: str
    food_safety_information: str | None
    restaurant_name: str
    campus_location: str
    created_at: datetime
    availability_status: Literal["available", "sold_out"]


class StudentFoodListingPage(BaseModel):
    items: list[StudentFoodListingResponse]
    total: int
    page: int
    page_size: int
    pages: int


class StudentFoodCategories(BaseModel):
    categories: list[str]
