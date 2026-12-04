from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import case, func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.booking import Booking
from app.models.inventory_movement import InventoryMovement
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.inventory import (
    InventoryAdjustment,
    InventoryMovementResponse,
    InventorySummary,
)
from app.services.inventory import record_inventory_movement
from app.services.listings import validate_publishable_listing


router = APIRouter(
    prefix="/api/restaurant/inventory",
    tags=["Restaurant Inventory"],
)

Partner = Depends(require_role(UserRole.RESTAURANT_PARTNER))
RESERVED_STATUSES = ("pending", "confirmed", "ready_for_pickup")
STOCKED_ORDER_STATUSES = (
    "pending",
    "confirmed",
    "ready_for_pickup",
    "completed",
    "no_show",
)


def _get_restaurant_profile(db: Session, owner: User) -> RestaurantProfile:
    profile = (
        db.query(RestaurantProfile)
        .filter(RestaurantProfile.owner_user_id == owner.id)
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
    owner: User,
    listing_id: int,
    *,
    lock: bool = False,
) -> FoodListing:
    query = (
        db.query(FoodListing)
        .join(RestaurantProfile)
        .filter(
            FoodListing.id == listing_id,
            FoodListing.status != "removed",
            RestaurantProfile.owner_user_id == owner.id,
        )
    )
    if lock:
        query = query.with_for_update()
    listing = query.first()
    if listing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Food listing not found",
        )
    return listing


def _inventory_summary(
    listing: FoodListing,
    reserved_quantity: int,
    stocked_booking_quantity: int,
) -> InventorySummary:
    return InventorySummary(
        listing_id=listing.id,
        food_name=listing.food_name,
        listing_status=listing.status,
        total_quantity=listing.available_quantity + stocked_booking_quantity,
        available_quantity=listing.available_quantity,
        reserved_quantity=reserved_quantity,
        sold_out=listing.available_quantity == 0,
    )


def _booking_quantities(db: Session, listing_id: int) -> tuple[int, int]:
    totals = db.query(
        func.coalesce(
            func.sum(
                case(
                    (Booking.status.in_(RESERVED_STATUSES), Booking.quantity),
                    else_=0,
                )
            ),
            0,
        ),
        func.coalesce(
            func.sum(
                case(
                    (
                        Booking.status.in_(STOCKED_ORDER_STATUSES),
                        Booking.quantity,
                    ),
                    else_=0,
                )
            ),
            0,
        ),
    ).filter(Booking.listing_id == listing_id).one()
    return int(totals[0]), int(totals[1])


def _summary_for_listing(db: Session, listing: FoodListing) -> InventorySummary:
    reserved, stocked = _booking_quantities(db, listing.id)
    return _inventory_summary(listing, reserved, stocked)


@router.get("", response_model=list[InventorySummary])
def get_restaurant_inventory(
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    profile = _get_restaurant_profile(db, current_user)
    reserved_bookings = (
        db.query(
            Booking.listing_id.label("listing_id"),
            func.sum(Booking.quantity).label("quantity"),
        )
        .filter(Booking.status.in_(RESERVED_STATUSES))
        .group_by(Booking.listing_id)
        .subquery()
    )
    stocked_bookings = (
        db.query(
            Booking.listing_id.label("listing_id"),
            func.sum(Booking.quantity).label("quantity"),
        )
        .filter(Booking.status.in_(STOCKED_ORDER_STATUSES))
        .group_by(Booking.listing_id)
        .subquery()
    )
    inventory_rows = (
        db.query(
            FoodListing,
            func.coalesce(reserved_bookings.c.quantity, 0),
            func.coalesce(stocked_bookings.c.quantity, 0),
        )
        .outerjoin(
            reserved_bookings,
            reserved_bookings.c.listing_id == FoodListing.id,
        )
        .outerjoin(
            stocked_bookings,
            stocked_bookings.c.listing_id == FoodListing.id,
        )
        .filter(
            FoodListing.restaurant_id == profile.id,
            FoodListing.status != "removed",
        )
        .order_by(FoodListing.food_name, FoodListing.id)
        .all()
    )
    return [
        _inventory_summary(listing, int(reserved), int(stocked))
        for listing, reserved, stocked in inventory_rows
    ]


@router.get("/{listing_id}", response_model=InventorySummary)
def get_restaurant_listing_inventory(
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    listing = _get_owned_listing(db, current_user, listing_id)
    return _summary_for_listing(db, listing)


@router.patch("/{listing_id}", response_model=InventorySummary)
def adjust_restaurant_listing_inventory(
    adjustment: InventoryAdjustment,
    listing_id: int = Path(gt=0),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    try:
        listing = _get_owned_listing(db, current_user, listing_id, lock=True)
        previous_quantity = listing.available_quantity
        new_quantity = adjustment.available_quantity
        if new_quantity == previous_quantity:
            return _summary_for_listing(db, listing)

        listing.available_quantity = new_quantity
        if new_quantity == 0 and listing.status in ("published", "available"):
            listing.status = "sold_out"
        elif new_quantity > 0 and listing.status == "sold_out":
            validate_publishable_listing(listing)
            listing.status = "published"

        record_inventory_movement(
            db,
            listing_id=listing.id,
            booking_id=None,
            movement_type="manual_adjustment",
            previous_quantity=previous_quantity,
            new_quantity=new_quantity,
            reason=adjustment.reason,
        )
        db.commit()
        db.refresh(listing)
        return _summary_for_listing(db, listing)
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise


@router.get(
    "/{listing_id}/history",
    response_model=list[InventoryMovementResponse],
)
def get_restaurant_inventory_history(
    listing_id: int = Path(gt=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    current_user: User = Partner,
    db: Session = Depends(get_db),
):
    _get_owned_listing(db, current_user, listing_id)
    return (
        db.query(InventoryMovement)
        .filter(InventoryMovement.listing_id == listing_id)
        .order_by(
            InventoryMovement.created_at.desc(),
            InventoryMovement.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
