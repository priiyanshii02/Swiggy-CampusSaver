from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PaginationResponse(BaseModel):
    page: int
    page_size: int
    total_records: int
    total_pages: int


class AdminDashboardResponse(BaseModel):
    total_users: int
    total_students: int
    total_restaurant_partners: int
    total_event_organizers: int
    total_food_listings: int
    published_listings: int
    paused_listings: int
    total_bookings: int
    pending_bookings: int
    completed_bookings: int
    total_campus_events: int
    upcoming_events: int
    total_quotations: int
    pending_reports: int


class AdminUserResponse(ORMResponse):
    id: int
    full_name: str
    email: str
    phone: str | None
    role: Literal[
        "student",
        "restaurant_partner",
        "event_organizer",
        "admin",
    ]
    is_active: bool
    created_at: datetime
    restaurant_profile: dict | None = None


class AdminUserListResponse(BaseModel):
    items: list[AdminUserResponse]
    pagination: PaginationResponse


class AdminStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class AdminListingStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["paused", "removed"]
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminListingResponse(ORMResponse):
    id: int
    restaurant_id: int
    restaurant_name: str
    food_name: str
    category: str
    available_quantity: int
    regular_price: Decimal
    discounted_price: Decimal
    location: str
    status: str
    created_at: datetime
    updated_at: datetime


class AdminListingListResponse(BaseModel):
    items: list[AdminListingResponse]
    pagination: PaginationResponse


class AdminBookingResponse(ORMResponse):
    id: int
    student_id: int
    student_name: str
    listing_id: int
    food_name: str
    restaurant_name: str
    quantity: int
    unit_price: Decimal | None
    total_amount: Decimal
    status: str
    booking_date: datetime
    pickup_information: str | None


class AdminBookingListResponse(BaseModel):
    items: list[AdminBookingResponse]
    pagination: PaginationResponse


class AdminEventResponse(ORMResponse):
    id: int
    organizer_id: int
    organizer_name: str
    event_name: str
    event_date: date
    start_time: str
    end_time: str
    venue: str
    campus_location: str
    expected_attendees: int
    budget: Decimal
    status: str
    created_at: datetime


class AdminEventListResponse(BaseModel):
    items: list[AdminEventResponse]
    pagination: PaginationResponse


class AdminReportStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["pending", "under_review", "resolved", "rejected"]
    admin_notes: str | None = Field(default=None, max_length=5000)

    @field_validator("admin_notes")
    @classmethod
    def strip_report_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AdminReportResponse(ORMResponse):
    id: int
    reported_by: int
    reporter_name: str
    related_listing_id: int | None
    related_booking_id: int | None
    related_user_id: int | None
    related_event_id: int | None
    description: str
    admin_notes: str | None
    status: Literal["pending", "under_review", "resolved", "rejected"]
    created_at: datetime
    updated_at: datetime


class AdminReportListResponse(BaseModel):
    items: list[AdminReportResponse]
    pagination: PaginationResponse


class AdminAuditLogResponse(ORMResponse):
    id: int
    admin_id: int
    admin_name: str
    action_type: str
    target_entity: str
    target_entity_id: int | None
    description: str
    created_at: datetime


class AdminAuditLogListResponse(BaseModel):
    items: list[AdminAuditLogResponse]
    pagination: PaginationResponse
