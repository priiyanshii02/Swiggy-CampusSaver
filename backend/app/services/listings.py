from fastapi import HTTPException, status

from app.models.listing import FoodListing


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
