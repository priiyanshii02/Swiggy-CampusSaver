from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.campus import (
    FOOD_CATEGORIES,
    FoodListingCreate,
    FoodListingResponse,
    FoodListingUpdate,
)
from app.services.listings import validate_publishable_listing
from app.services.inventory import record_inventory_movement


router = APIRouter(
    prefix="/api/restaurant/listings",
    tags=["Restaurant Listings"],
)

Partner = Depends(require_role(UserRole.RESTAURANT_PARTNER))
ListingFilter = Literal["all", "published", "draft", "paused"]
ACTIVE_LISTING_STATUSES = {"published", "available"}


def _get_restaurant_profile(db: Session, user: User) -> RestaurantProfile:
    profile = (
        db.query(RestaurantProfile)
        .filter(RestaurantProfile.owner_user_id == user.id)
        .first()
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Restaurant profile is not set up for this account",
        )
    return profile


def _get_owned_listing(
    db: Session,
    user: User,
    listing_id: int,
    include_removed: bool = False,
    lock: bool = False,
) -> FoodListing:
    query = (
        db.query(FoodListing)
        .join(RestaurantProfile)
        .filter(
            FoodListing.id == listing_id,
            RestaurantProfile.owner_user_id == user.id,
        )
    )
    if not include_removed:
        query = query.filter(FoodListing.status != "removed")
    if lock:
        query = query.with_for_update()

    listing = query.first()
    if listing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Food listing not found",
        )
    return listing


def _values_from_payload(payload: FoodListingCreate | FoodListingUpdate) -> dict:
    values = payload.model_dump()
    if isinstance(payload, FoodListingUpdate) and "pickup_date" not in payload.model_fields_set:
        values.pop("pickup_date", None)
    values["image_url"] = (
        str(payload.image_url)
        if payload.image_url is not None
        else None
    )
    return values


@router.post(
    "",
    response_model=FoodListingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_food_listing(
    listing_data: FoodListingCreate,
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    profile = _get_restaurant_profile(db, current_user)
    listing = FoodListing(
        restaurant_id=profile.id,
        status="draft",
        **_values_from_payload(listing_data),
    )
    db.add(listing)
    db.flush()
    record_inventory_movement(
        db,
        listing_id=listing.id,
        booking_id=None,
        movement_type="initial_stock",
        previous_quantity=0,
        new_quantity=listing.available_quantity,
        reason="Initial available stock for food listing",
    )
    db.commit()
    db.refresh(listing)
    return listing


@router.get("", response_model=list[FoodListingResponse])
def get_food_listings(
    listing_status: ListingFilter = "all",
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    profile = _get_restaurant_profile(db, current_user)
    query = db.query(FoodListing).filter(
        FoodListing.restaurant_id == profile.id,
        FoodListing.status != "removed",
    )
    if listing_status == "published":
        query = query.filter(
            FoodListing.status.in_(ACTIVE_LISTING_STATUSES)
        )
    elif listing_status != "all":
        query = query.filter(FoodListing.status == listing_status)

    return query.order_by(FoodListing.created_at.desc(), FoodListing.id.desc()).all()


@router.get("/{listing_id}", response_model=FoodListingResponse)
def get_food_listing(
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    return _get_owned_listing(db, current_user, listing_id)


@router.put("/{listing_id}", response_model=FoodListingResponse)
def update_food_listing(
    listing_data: FoodListingUpdate,
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    listing = _get_owned_listing(db, current_user, listing_id, lock=True)
    if (
        listing_data.category not in FOOD_CATEGORIES
        and listing_data.category != listing.category
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Select a valid food category",
        )

    previous_quantity = listing.available_quantity
    for field_name, value in _values_from_payload(listing_data).items():
        setattr(listing, field_name, value)

    if listing.available_quantity > 0 and listing.status == "sold_out":
        listing.status = "published"
    if listing.status in ACTIVE_LISTING_STATUSES:
        validate_publishable_listing(listing)

    if listing.available_quantity != previous_quantity:
        record_inventory_movement(
            db,
            listing_id=listing.id,
            booking_id=None,
            movement_type="manual_adjustment",
            previous_quantity=previous_quantity,
            new_quantity=listing.available_quantity,
            reason="Available quantity changed via listing edit",
        )

    db.commit()
    db.refresh(listing)
    return listing


@router.patch("/{listing_id}/publish", response_model=FoodListingResponse)
def publish_food_listing(
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    listing = _get_owned_listing(db, current_user, listing_id)
    if listing.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft listings can be published",
        )

    validate_publishable_listing(listing)
    listing.status = "published"
    db.commit()
    db.refresh(listing)
    return listing


@router.patch("/{listing_id}/pause", response_model=FoodListingResponse)
def pause_food_listing(
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    listing = _get_owned_listing(db, current_user, listing_id)
    if listing.status not in ACTIVE_LISTING_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only published listings can be paused",
        )

    listing.status = "paused"
    db.commit()
    db.refresh(listing)
    return listing


@router.patch("/{listing_id}/resume", response_model=FoodListingResponse)
def resume_food_listing(
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    listing = _get_owned_listing(db, current_user, listing_id)
    if listing.status != "paused":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only paused listings can be resumed",
        )

    validate_publishable_listing(listing)
    listing.status = "published"
    db.commit()
    db.refresh(listing)
    return listing


@router.delete("/{listing_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_food_listing(
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    listing = _get_owned_listing(
        db,
        current_user,
        listing_id,
        include_removed=True,
    )
    if listing.status != "removed":
        listing.status = "removed"
        db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
