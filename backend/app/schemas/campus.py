from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

FOOD_CATEGORIES = (
    "meals",
    "snacks",
    "bakery",
    "beverages",
    "desserts",
    "produce",
    "other",
)
FoodCategory = Literal[
    "meals",
    "snacks",
    "bakery",
    "beverages",
    "desserts",
    "produce",
    "other",
]
EventStatus = Literal["draft", "open", "confirmed", "completed", "cancelled"]
QuotationStatus = Literal[
    "submitted",
    "under_review",
    "accepted",
    "rejected",
    "withdrawn",
    "expired",
]
QuotationRequestStatus = Literal[
    "requested",
    "submitted",
    "under_review",
    "accepted",
    "rejected",
    "withdrawn",
    "expired",
]


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RestaurantProfileCreate(BaseModel):
    restaurant_name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    address: str = Field(min_length=1, max_length=255)
    campus_location: str = Field(min_length=1, max_length=150)
    contact_information: str = Field(min_length=1, max_length=255)


class RestaurantProfileResponse(ORMResponse):
    id: int
    owner_user_id: int
    restaurant_name: str
    description: str | None
    address: str
    campus_location: str
    contact_information: str
    approval_status: Literal["pending", "approved", "rejected", "suspended"]
    created_at: datetime | None


class MyRestaurantProfileResponse(BaseModel):
    restaurant_id: int
    restaurant_name: str
    campus_location: str
    approval_status: Literal["pending", "approved", "rejected", "suspended"]


class FoodListingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_name: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    category: FoodCategory
    available_quantity: int = Field(ge=0)
    regular_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    discounted_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    pickup_date: date | None = None
    pickup_start_time: time
    pickup_end_time: time
    location: str = Field(min_length=1, max_length=255)
    food_safety_information: str | None = None
    image_url: HttpUrl | None = None

    @field_validator("food_name", "description", "location")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_prices_and_pickup_window(self):
        if self.discounted_price > self.regular_price:
            raise ValueError("discounted_price cannot exceed regular_price")
        from app.services.pickup_schedule import validate_pickup_schedule
        validate_pickup_schedule(self.pickup_date, self.pickup_start_time, self.pickup_end_time)
        return self


class FoodListingUpdate(FoodListingCreate):
    category: str = Field(min_length=1, max_length=80)


class FoodListingResponse(ORMResponse):
    id: int
    restaurant_id: int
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
    status: Literal[
        "draft",
        "published",
        "paused",
        "removed",
        "available",
        "sold_out",
        "expired",
        "cancelled",
    ]
    created_at: datetime
    updated_at: datetime


class BookingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    pickup_information: str | None = Field(default=None, max_length=1000)

    @field_validator("pickup_information")
    @classmethod
    def strip_pickup_information(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class BookingResponse(ORMResponse):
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
        "cancelled",
        "completed",
        "no_show",
    ]
    booking_date: datetime
    pickup_information: str | None


class CampusEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    event_date: date
    start_time: time
    end_time: time
    venue: str = Field(min_length=1, max_length=255)
    campus_location: str = Field(min_length=1, max_length=150)
    expected_attendees: int = Field(gt=0)
    food_requirements: str = Field(min_length=1)
    dietary_preferences: str | None = None
    special_instructions: str | None = None
    budget: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

    @field_validator(
        "event_name",
        "venue",
        "campus_location",
        "food_requirements",
    )
    @classmethod
    def strip_event_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank")
        return cleaned

    @field_validator("description", "dietary_preferences", "special_instructions")
    @classmethod
    def strip_event_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("event_date")
    @classmethod
    def require_future_event_date(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("event_date must be today or a future date")
        return value

    @field_validator("start_time", "end_time")
    @classmethod
    def require_local_event_time(cls, value: time) -> time:
        if value.tzinfo is not None and value.utcoffset() is not None:
            raise ValueError("event times must use campus local time without an offset")
        return value

    @model_validator(mode="after")
    def validate_event_schedule(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        if (
            self.event_date == date.today()
            and self.start_time <= datetime.now().time()
        ):
            raise ValueError("event start_time must be in the future")
        return self


class CampusEventUpdate(CampusEventCreate):
    pass


class CampusEventStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: EventStatus


class CampusEventResponse(ORMResponse):
    id: int
    organizer_id: int
    event_name: str
    description: str | None
    event_date: date
    start_time: time
    end_time: time
    venue: str
    campus_location: str
    expected_attendees: int
    food_requirements: str
    dietary_preferences: str | None
    special_instructions: str | None
    budget: Decimal
    status: EventStatus
    created_at: datetime
    updated_at: datetime


class RestaurantQuotationResponse(ORMResponse):
    id: int
    event_id: int
    restaurant_id: int
    quoted_amount: Decimal
    food_details: str
    menu_description: str | None
    quantity_offered: int | None
    pricing_unit: Literal["per_person", "per_item"] | None
    price_per_unit: Decimal | None
    additional_charges: Decimal
    preparation_delivery_details: str | None
    terms_and_conditions: str | None
    valid_until: datetime | None
    status: QuotationStatus
    submission_date: datetime


class QuotationRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurant_ids: list[int] = Field(min_length=1, max_length=50)
    food_requirements: str | None = Field(default=None, min_length=1)
    required_quantities: dict[str, int] = Field(min_length=1)
    number_of_attendees: int | None = Field(default=None, gt=0)
    dietary_preferences: str | None = None
    fulfillment_type: Literal["delivery", "pickup"]
    fulfillment_details: str = Field(min_length=1, max_length=2000)
    budget: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    additional_instructions: str | None = None

    @field_validator("restaurant_ids")
    @classmethod
    def validate_restaurant_ids(cls, values: list[int]) -> list[int]:
        if any(restaurant_id <= 0 for restaurant_id in values):
            raise ValueError("restaurant_ids must contain positive IDs")
        if len(set(values)) != len(values):
            raise ValueError("restaurant_ids must not contain duplicates")
        return values

    @field_validator("required_quantities")
    @classmethod
    def validate_required_quantities(
        cls,
        values: dict[str, int],
    ) -> dict[str, int]:
        cleaned = {name.strip(): quantity for name, quantity in values.items()}
        if any(not name for name in cleaned):
            raise ValueError("quantity item names cannot be blank")
        if any(quantity <= 0 for quantity in cleaned.values()):
            raise ValueError("required quantities must be positive")
        return cleaned

    @field_validator(
        "food_requirements",
        "fulfillment_details",
        "dietary_preferences",
        "additional_instructions",
    )
    @classmethod
    def strip_request_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned and value is not None:
            raise ValueError("This field cannot be blank")
        return cleaned


class QuotationRequestResponse(ORMResponse):
    id: int
    event_id: int
    organizer_id: int
    restaurant_id: int
    food_requirements: str
    required_quantities: dict[str, int]
    number_of_attendees: int
    dietary_preferences: str | None
    fulfillment_type: Literal["delivery", "pickup"]
    fulfillment_details: str
    event_date: date
    start_time: time
    end_time: time
    venue: str
    campus_location: str
    budget: Decimal
    additional_instructions: str | None
    status: QuotationRequestStatus
    created_at: datetime
    event_name: str
    restaurant_name: str


class RestaurantQuotationView(RestaurantQuotationResponse):
    restaurant_name: str


class RestaurantQuotationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quoted_amount: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    food_details: str = Field(min_length=1, max_length=5000)
    menu_description: str | None = Field(default=None, max_length=5000)
    quantity_offered: int = Field(gt=0)
    pricing_unit: Literal["per_person", "per_item"]
    price_per_unit: Decimal = Field(
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    additional_charges: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    preparation_delivery_details: str = Field(min_length=1, max_length=2000)
    terms_and_conditions: str | None = Field(default=None, max_length=5000)
    valid_until: datetime

    @field_validator(
        "food_details",
        "menu_description",
        "preparation_delivery_details",
        "terms_and_conditions",
    )
    @classmethod
    def strip_quotation_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank")
        return cleaned

    @field_validator("valid_until")
    @classmethod
    def require_future_validity(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("valid_until must include a timezone")
        if value <= datetime.now(value.tzinfo):
            raise ValueError("valid_until must be in the future")
        return value

    @model_validator(mode="after")
    def validate_quoted_total(self):
        expected = (
            self.price_per_unit * self.quantity_offered
            + self.additional_charges
        )
        if abs(self.quoted_amount - expected) > Decimal("0.01"):
            raise ValueError(
                "quoted_amount must equal unit price times quantity plus charges"
            )
        return self


class QuotationStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["under_review", "rejected", "withdrawn", "expired"]


class EventOrderStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["preparing", "ready", "completed", "cancelled"]


class EventOrderResponse(ORMResponse):
    id: int
    event_id: int
    request_id: int | None
    accepted_quotation_id: int
    restaurant_id: int
    total_amount: Decimal
    status: Literal["confirmed", "preparing", "ready", "completed", "cancelled"]
    created_at: datetime
    updated_at: datetime


class EventOrderView(EventOrderResponse):
    event_name: str
    restaurant_name: str


class RestaurantDirectoryItem(ORMResponse):
    id: int
    restaurant_name: str
    campus_location: str


class IssueReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    related_listing_id: int | None = Field(default=None, gt=0)
    related_booking_id: int | None = Field(default=None, gt=0)
    related_user_id: int | None = Field(default=None, gt=0)
    related_event_id: int | None = Field(default=None, gt=0)
    description: str = Field(min_length=1, max_length=5000)

    @field_validator("description")
    @classmethod
    def strip_report_description(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Description cannot be blank")
        return cleaned


class IssueReportResponse(ORMResponse):
    id: int
    reported_by: int
    related_listing_id: int | None
    related_booking_id: int | None
    related_user_id: int | None
    related_event_id: int | None
    description: str
    admin_notes: str | None
    status: Literal["pending", "under_review", "resolved", "rejected"]
    created_at: datetime
    updated_at: datetime
