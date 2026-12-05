from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.booking import Booking
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.routers.student_bookings import cancel_student_booking
from app.schemas.student_booking import (
    RestaurantOrderStatusUpdate,
    StudentOrderResponse,
)


student_router = APIRouter(
    prefix="/api/student/orders",
    tags=["Student Orders"],
)
restaurant_router = APIRouter(
    prefix="/api/restaurant/orders",
    tags=["Restaurant Orders"],
)

Student = Depends(require_role(UserRole.STUDENT))
RestaurantPartner = Depends(require_role(UserRole.RESTAURANT_PARTNER))
OrderStatusFilter = Literal[
    "pending",
    "confirmed",
    "ready_for_pickup",
    "completed",
    "cancelled",
    "no_show",
]
RESTAURANT_TRANSITIONS = {
    "pending": "confirmed",
    "confirmed": "ready_for_pickup",
    "ready_for_pickup": "completed",
}


def _order_query(db: Session):
    return (
        db.query(Booking)
        .join(Booking.listing)
        .join(FoodListing.restaurant)
        .options(
            joinedload(Booking.listing).joinedload(FoodListing.restaurant),
            joinedload(Booking.student),
        )
    )


def _order_response(
    booking: Booking,
    include_student_name: bool = False,
) -> StudentOrderResponse:
    listing = booking.listing
    response = StudentOrderResponse(
        id=booking.id,
        listing_id=booking.listing_id,
        quantity=booking.quantity,
        unit_price=booking.unit_price,
        total_amount=booking.total_amount,
        status=booking.status,
        booking_date=booking.booking_date,
        pickup_information=booking.pickup_information,
        food_name=listing.food_name,
        image_url=listing.image_url,
        restaurant_name=listing.restaurant.restaurant_name,
        category=listing.category,
        pickup_location=listing.location,
        pickup_start_time=listing.pickup_start_time,
        pickup_end_time=listing.pickup_end_time,
        pickup_date=listing.pickup_date,
        student_name=(
            booking.student.full_name if include_student_name else None
        ),
    )
    return response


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


def _get_student_order(db: Session, student_id: int, order_id: int) -> Booking:
    booking = (
        _order_query(db)
        .filter(
            Booking.id == order_id,
            Booking.student_id == student_id,
        )
        .first()
    )
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    return booking


def _get_restaurant_order(
    db: Session,
    restaurant_id: int,
    order_id: int,
) -> Booking:
    booking = (
        _order_query(db)
        .filter(
            Booking.id == order_id,
            FoodListing.restaurant_id == restaurant_id,
        )
        .first()
    )
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    return booking


@student_router.get("", response_model=list[StudentOrderResponse])
def get_student_orders(
    order_status: OrderStatusFilter | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    query = _order_query(db).filter(Booking.student_id == current_user.id)
    if order_status is not None:
        query = query.filter(Booking.status == order_status)
    bookings = (
        query.order_by(Booking.booking_date.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [_order_response(booking) for booking in bookings]


@student_router.get("/{order_id}", response_model=StudentOrderResponse)
def get_student_order(
    order_id: int = Path(gt=0),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    return _order_response(
        _get_student_order(db, current_user.id, order_id)
    )


@student_router.patch(
    "/{order_id}/cancel",
    response_model=StudentOrderResponse,
)
def cancel_student_order(
    order_id: int = Path(gt=0),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    cancel_student_booking(
        order_id,
        current_user=current_user,
        db=db,
    )
    return _order_response(
        _get_student_order(db, current_user.id, order_id)
    )


@restaurant_router.get("", response_model=list[StudentOrderResponse])
def get_restaurant_orders(
    order_status: OrderStatusFilter | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = RestaurantPartner,
    db: Session = Depends(get_db),
):
    profile = _get_restaurant_profile(db, current_user)
    query = _order_query(db).filter(FoodListing.restaurant_id == profile.id)
    if order_status is not None:
        query = query.filter(Booking.status == order_status)
    bookings = (
        query.order_by(Booking.booking_date.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [
        _order_response(booking, include_student_name=True)
        for booking in bookings
    ]


@restaurant_router.get("/{order_id}", response_model=StudentOrderResponse)
def get_restaurant_order(
    order_id: int = Path(gt=0),
    current_user: User = RestaurantPartner,
    db: Session = Depends(get_db),
):
    profile = _get_restaurant_profile(db, current_user)
    booking = _get_restaurant_order(db, profile.id, order_id)
    return _order_response(booking, include_student_name=True)


@restaurant_router.patch(
    "/{order_id}/status",
    response_model=StudentOrderResponse,
)
def update_restaurant_order_status(
    update_data: RestaurantOrderStatusUpdate,
    order_id: int = Path(gt=0),
    current_user: User = RestaurantPartner,
    db: Session = Depends(get_db),
):
    profile = _get_restaurant_profile(db, current_user)
    try:
        changed = False
        for previous_status, next_status in RESTAURANT_TRANSITIONS.items():
            if update_data.status != next_status:
                continue
            result = db.execute(
                update(Booking)
                .where(
                    Booking.id == order_id,
                    Booking.status == previous_status,
                    Booking.listing.has(
                        FoodListing.restaurant_id == profile.id
                    ),
                )
                .values(status=next_status)
                .execution_options(synchronize_session=False)
            )
            changed = result.rowcount == 1
            break

        if not changed:
            booking = _get_restaurant_order(db, profile.id, order_id)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Order cannot transition from '{booking.status}' "
                    f"to '{update_data.status}'"
                ),
            )

        db.commit()
        booking = _get_restaurant_order(db, profile.id, order_id)
        return _order_response(booking, include_student_name=True)
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
