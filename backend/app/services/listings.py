from fastapi import HTTPException, status

from app.models.listing import FoodListing
from app.services.pickup_schedule import validate_pickup_schedule


def validate_publishable_listing(listing: FoodListing) -> None:
    missing_fields = []
    for field_name in ("food_name", "description", "category", "location"):
        value = getattr(listing, field_name)
        if not value or not value.strip():
            missing_fields.append(field_name.replace("_", " "))

    if listing.available_quantity <= 0:
        missing_fields.append("quantity must be greater than zero")
    if listing.regular_price < 0 or listing.discounted_price < 0:
        missing_fields.append("prices must be non-negative")
    if listing.discounted_price > listing.regular_price:
        missing_fields.append("discounted price cannot exceed regular price")
    if (
        listing.pickup_start_time is None
        or listing.pickup_end_time is None
        or listing.pickup_end_time <= listing.pickup_start_time
    ):
        missing_fields.append("pickup end time must be after pickup start time")
    if listing.pickup_date is None:
        missing_fields.append("pickup date is required before publishing")
    elif listing.pickup_start_time is not None and listing.pickup_end_time is not None:
        try:
            validate_pickup_schedule(listing.pickup_date, listing.pickup_start_time, listing.pickup_end_time)
        except ValueError as exc:
            missing_fields.append(str(exc))
    if (
        not listing.food_safety_information
        or not listing.food_safety_information.strip()
    ):
        missing_fields.append("food safety information")

    if missing_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": "Listing is incomplete and cannot be published",
                "fields": missing_fields,
            },
        )
