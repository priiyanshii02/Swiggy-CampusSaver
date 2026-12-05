import math
from datetime import time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import and_, case, func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.services.pickup_schedule import campus_now
from app.schemas.student import (
    StudentFoodCategories,
    StudentFoodListingPage,
    StudentFoodListingResponse,
)


router = APIRouter(
    prefix="/api/student",
    tags=["Student Food Discovery"],
)

Student = Depends(require_role(UserRole.STUDENT))
DISCOVERABLE_STATUSES = ("published", "available")
SortOrder = Literal["price_asc", "price_desc", "newest", "discount_desc"]


def _not_expired_filter():
    local_now = campus_now()
    return or_(
        FoodListing.pickup_date.is_(None),
        FoodListing.pickup_date > local_now.date(),
        and_(FoodListing.pickup_date == local_now.date(), FoodListing.pickup_end_time > local_now.time().replace(tzinfo=None)),
    )


def _discovery_query(db: Session):
    return (
        db.query(FoodListing)
        .join(FoodListing.restaurant)
        .options(joinedload(FoodListing.restaurant))
        .filter(FoodListing.status.in_(DISCOVERABLE_STATUSES))
        .filter(_not_expired_filter())
    )


def _clean_filter(value: str | None, field_name: str) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{field_name} cannot be blank",
        )
    return cleaned


def _listing_response(listing: FoodListing) -> StudentFoodListingResponse:
    payload = {
        field_name: getattr(listing, field_name)
        for field_name in (
            "id",
            "food_name",
            "description",
            "image_url",
            "category",
            "available_quantity",
            "regular_price",
            "discounted_price",
            "pickup_date",
            "pickup_start_time",
            "pickup_end_time",
            "location",
            "food_safety_information",
            "created_at",
        )
    }
    restaurant = getattr(listing, "restaurant")
    available_quantity = payload["available_quantity"]
    payload.update(
        {
            "restaurant_name": getattr(restaurant, "restaurant_name"),
            "campus_location": getattr(restaurant, "campus_location"),
            "availability_status": (
                "available" if available_quantity > 0 else "sold_out"
            ),
        }
    )
    return StudentFoodListingResponse.model_validate(payload)


@router.get("/listings", response_model=StudentFoodListingPage)
def get_student_listings(
    q: str | None = Query(default=None, min_length=1, max_length=100),
    category: str | None = Query(default=None, min_length=1, max_length=80),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    location: str | None = Query(default=None, min_length=1, max_length=150),
    restaurant: str | None = Query(default=None, min_length=1, max_length=150),
    pickup_time: time | None = Query(default=None),
    available_only: bool = Query(default=True),
    sort_by: SortOrder = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=48),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    del current_user
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="min_price cannot exceed max_price",
        )

    query = _discovery_query(db)
    if available_only:
        query = query.filter(FoodListing.available_quantity > 0)

    search_term = _clean_filter(q, "q")
    if search_term:
        pattern = f"%{search_term}%"
        query = query.filter(
            or_(
                FoodListing.food_name.ilike(pattern),
                FoodListing.description.ilike(pattern),
                FoodListing.category.ilike(pattern),
                RestaurantProfile.restaurant_name.ilike(pattern),
            )
        )

    category_value = _clean_filter(category, "category")
    if category_value:
        query = query.filter(
            func.lower(FoodListing.category) == category_value.lower()
        )

    if min_price is not None:
        query = query.filter(FoodListing.discounted_price >= min_price)
    if max_price is not None:
        query = query.filter(FoodListing.discounted_price <= max_price)

    location_value = _clean_filter(location, "location")
    if location_value:
        pattern = f"%{location_value}%"
        query = query.filter(
            or_(
                FoodListing.location.ilike(pattern),
                RestaurantProfile.campus_location.ilike(pattern),
            )
        )

    restaurant_value = _clean_filter(restaurant, "restaurant")
    if restaurant_value:
        query = query.filter(
            RestaurantProfile.restaurant_name.ilike(
                f"%{restaurant_value}%"
            )
        )

    if pickup_time is not None:
        query = query.filter(
            FoodListing.pickup_start_time <= pickup_time,
            FoodListing.pickup_end_time >= pickup_time,
        )

    if sort_by == "price_asc":
        ordering = (
            FoodListing.discounted_price.asc(),
            FoodListing.created_at.desc(),
            FoodListing.id.desc(),
        )
    elif sort_by == "price_desc":
        ordering = (
            FoodListing.discounted_price.desc(),
            FoodListing.created_at.desc(),
            FoodListing.id.desc(),
        )
    elif sort_by == "discount_desc":
        discount_ratio = case(
            (
                FoodListing.regular_price > 0,
                (FoodListing.regular_price - FoodListing.discounted_price)
                / FoodListing.regular_price,
            ),
            else_=0,
        )
        ordering = (
            discount_ratio.desc(),
            FoodListing.created_at.desc(),
            FoodListing.id.desc(),
        )
    else:
        ordering = (
            FoodListing.created_at.desc(),
            FoodListing.id.desc(),
        )

    total = query.order_by(None).count()
    listings = (
        query.order_by(*ordering)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return StudentFoodListingPage(
        items=[_listing_response(listing) for listing in listings],
        total=total,
        page=page,
        page_size=page_size,
        pages=math.ceil(total / page_size),
    )


@router.get("/listings/{listing_id}", response_model=StudentFoodListingResponse)
def get_student_listing(
    listing_id: int = Path(gt=0),
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    del current_user
    listing = (
        _discovery_query(db)
        .filter(FoodListing.id == listing_id)
        .first()
    )
    if listing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Food listing not found",
        )
    return _listing_response(listing)


@router.get("/categories", response_model=StudentFoodCategories)
def get_student_categories(
    current_user: User = Student,
    db: Session = Depends(get_db),
):
    del current_user
    categories = (
        db.query(FoodListing.category)
        .join(FoodListing.restaurant)
        .filter(
            FoodListing.status.in_(DISCOVERABLE_STATUSES),
            FoodListing.available_quantity > 0,
            _not_expired_filter(),
        )
        .distinct()
        .order_by(FoodListing.category)
        .all()
    )
    return StudentFoodCategories(categories=[category for (category,) in categories])
