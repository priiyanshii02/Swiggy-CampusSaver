from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import and_, func, or_, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.booking import Booking
from app.models.listing import FoodListing
from app.models.user import User
from app.schemas.campus import BookingCreate
from app.schemas.student_booking import StudentBookingResponse
from app.services.inventory import record_inventory_movement
from app.services.pickup_schedule import campus_now, pickup_deadline_expired


router = APIRouter(
    prefix="/api/student/bookings",
    tags=["Student Bookings"],
)

Student = Depends(require_role(UserRole.STUDENT))
BOOKABLE_STATUSES = ("published", "available")
CANCELLABLE_STATUSES = ("pending", "confirmed")
MAX_BOOKING_TOTAL = Decimal("99999999.99")


def _booking_query(db: Session):
    return (
        db.query(Booking)
        .join(Booking.listing)
        .options(
            joinedload(Booking.listing).joinedload(FoodListing.restaurant)
        )
    )


def _booking_response(booking: Booking) -> StudentBookingResponse:
    listing = booking.listing
    restaurant = listing.restaurant
    return StudentBookingResponse(
        id=booking.id,
        student_id=booking.student_id,
        listing_id=booking.listing_id,
        quantity=booking.quantity,
        unit_price=booking.unit_price,
        total_amount=booking.total_amount,
        status=booking.status,
        booking_date=booking.booking_date,
        pickup_information=booking.pickup_information,
        food_name=listing.food_name,
        image_url=listing.image_url,
        restaurant_name=restaurant.restaurant_name,
        category=listing.category,
        pickup_location=listing.location,
        pickup_start_time=listing.pickup_start_time,
        pickup_end_time=listing.pickup_end_time,
        pickup_date=listing.pickup_date,
    )


def _get_student_booking(
    db: Session,
    student_id: int,
    booking_id: int,
) -> Booking:
    booking = (
        _booking_query(db)
        .filter(
            Booking.id == booking_id,
            Booking.student_id == student_id,
        )
        .first()
    )
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    return booking


@router.post(
    "",
    response_model=StudentBookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_student_booking(
    booking_data: BookingCreate,
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    try:
        local_now = campus_now()
        pickup_not_expired = or_(
            FoodListing.pickup_date.is_(None),
            FoodListing.pickup_date > local_now.date(),
            and_(FoodListing.pickup_date == local_now.date(),
                 FoodListing.pickup_end_time > local_now.time().replace(tzinfo=None)),
        )
        reservation = db.execute(
            update(FoodListing)
            .where(
                FoodListing.id == booking_data.listing_id,
                FoodListing.status.in_(BOOKABLE_STATUSES),
                FoodListing.available_quantity >= booking_data.quantity,
                pickup_not_expired,
            )
            .values(
                available_quantity=(
                    FoodListing.available_quantity - booking_data.quantity
                ),
                updated_at=func.now(),
            )
            .execution_options(synchronize_session=False)
        )

        if reservation.rowcount != 1:
            listing = (
                db.query(FoodListing)
                .filter(FoodListing.id == booking_data.listing_id)
                .first()
            )
            if listing is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Food listing not found",
                )
            if listing.status not in BOOKABLE_STATUSES:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This food listing is no longer available for booking",
                )
            if pickup_deadline_expired(listing.pickup_date, listing.pickup_end_time):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This food listing's pickup window has expired",
                )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Requested quantity exceeds available stock",
            )

        listing = (
            db.query(FoodListing)
            .filter(FoodListing.id == booking_data.listing_id)
            .populate_existing()
            .with_for_update()
            .one()
        )
        previous_quantity = listing.available_quantity + booking_data.quantity
        if listing.available_quantity == 0:
            listing.status = "sold_out"
        if pickup_deadline_expired(listing.pickup_date, listing.pickup_end_time):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This food listing's pickup window has expired",
            )
        if (
            listing.pickup_start_time is None
            or listing.pickup_end_time is None
            or listing.pickup_start_time >= listing.pickup_end_time
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This listing has an invalid pickup window",
            )
        unit_price = Decimal(listing.discounted_price)
        total_amount = unit_price * booking_data.quantity
        if (
            unit_price < 0
            or total_amount < 0
            or total_amount > MAX_BOOKING_TOTAL
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This listing has an invalid booking price",
            )

        booking = Booking(
            student_id=current_user.id,
            listing_id=listing.id,
            quantity=booking_data.quantity,
            unit_price=unit_price,
            total_amount=total_amount,
            status="pending",
            pickup_information=booking_data.pickup_information,
        )
        db.add(booking)
        db.flush()
        record_inventory_movement(
            db,
            listing_id=listing.id,
            booking_id=booking.id,
            movement_type="booking_reserved",
            previous_quantity=previous_quantity,
            new_quantity=listing.available_quantity,
            reason="Food quantity reserved for a student booking",
        )
        db.commit()
        db.refresh(booking)
        return _booking_response(booking)
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise


@router.get("", response_model=list[StudentBookingResponse])
def get_student_bookings(
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    bookings = (
        _booking_query(db)
        .filter(Booking.student_id == current_user.id)
        .order_by(Booking.booking_date.desc(), Booking.id.desc())
        .all()
    )
    return [_booking_response(booking) for booking in bookings]


@router.get("/{booking_id}", response_model=StudentBookingResponse)
def get_student_booking(
    booking_id: int = Path(gt=0),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    booking = _get_student_booking(db, current_user.id, booking_id)
    return _booking_response(booking)


@router.post(
    "/{booking_id}/cancel",
    response_model=StudentBookingResponse,
)
def cancel_student_booking(
    booking_id: int = Path(gt=0),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    try:
        cancellation = db.execute(
            update(Booking)
            .where(
                Booking.id == booking_id,
                Booking.student_id == current_user.id,
                Booking.status.in_(CANCELLABLE_STATUSES),
            )
            .values(status="cancelled")
            .execution_options(synchronize_session=False)
        )
        if cancellation.rowcount != 1:
            booking = _get_student_booking(db, current_user.id, booking_id)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"A booking with status '{booking.status}' "
                    "cannot be cancelled"
                ),
            )

        booking = _get_student_booking(db, current_user.id, booking_id)
        listing = (
            db.query(FoodListing)
            .filter(FoodListing.id == booking.listing_id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if listing is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Food listing is no longer available for stock restoration",
            )
        previous_quantity = listing.available_quantity
        listing.available_quantity += booking.quantity
        if listing.status == "sold_out":
            listing.status = "published"
        record_inventory_movement(
            db,
            listing_id=listing.id,
            booking_id=booking.id,
            movement_type="booking_cancelled",
            previous_quantity=previous_quantity,
            new_quantity=listing.available_quantity,
            reason="Eligible booking cancelled; reserved food returned to stock",
        )

        db.commit()
        booking = _get_student_booking(db, current_user.id, booking_id)
        return _booking_response(booking)
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
