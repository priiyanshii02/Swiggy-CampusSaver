"""Read-only student food recommendations with bounded, explainable ranking."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.ml.student_recommendation import (DEFAULT_WEIGHTS, StudentPreferenceProfile,
    build_preference_profile, score_recommendations)
from app.models.booking import Booking
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.services.pickup_schedule import campus_now, pickup_window_datetimes

CANDIDATE_LIMIT = 500
MAX_LIMIT = 50


def _student_profile(db: Session, student_id: int) -> StudentPreferenceProfile:
    rows = db.query(
        Booking.status.label("status"), Booking.unit_price.label("unit_price"),
        FoodListing.category.label("category"), FoodListing.food_name.label("food_name"),
        FoodListing.description.label("description"), FoodListing.restaurant_id.label("restaurant_id"),
        RestaurantProfile.restaurant_name.label("restaurant_name"),
    ).outerjoin(FoodListing, FoodListing.id == Booking.listing_id).outerjoin(
        RestaurantProfile, RestaurantProfile.id == FoodListing.restaurant_id,
    ).filter(
        Booking.student_id == student_id, Booking.status == "completed",
    ).all()
    return build_preference_profile([dict(row._mapping) for row in rows])


def _validate_filters(*, campus_location: str | None, category: str | None,
                      min_price: Decimal | None, max_price: Decimal | None,
                      pickup_date: date | None, restaurant_id: int | None,
                      now: datetime | None = None) -> dict[str, Any]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValueError("min_price cannot exceed max_price")
    if category is not None:
        category = category.strip().casefold()
        if not category:
            raise ValueError("category cannot be blank")
        allowed = {"meals", "snacks", "bakery", "beverages", "desserts", "produce", "other"}
        if category not in allowed:
            raise ValueError("category is not a supported food category")
    if campus_location is not None:
        campus_location = campus_location.strip()
        if not campus_location:
            raise ValueError("campus_location cannot be blank")
    if restaurant_id is not None and restaurant_id <= 0:
        raise ValueError("restaurant_id must be positive")
    local_today = campus_now(now).date()
    if pickup_date is not None and pickup_date < local_today:
        raise ValueError("pickup_date must be today or a future date in Asia/Kolkata")
    return {"campus_location": campus_location, "category": category,
            "min_price": min_price, "max_price": max_price,
            "pickup_date": pickup_date, "restaurant_id": restaurant_id}


def get_student_recommendations(*, student_id: int, db: Session,
        campus_location: str | None = None, category: str | None = None,
        min_price: Decimal | None = None, max_price: Decimal | None = None,
        pickup_date: date | None = None, restaurant_id: int | None = None,
        limit: int = 10, offset: int = 0, now: datetime | None = None) -> dict[str, Any]:
    if limit < 1 or limit > MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    if offset < 0 or offset > 10000:
        raise ValueError("offset must be between 0 and 10000")
    local_now = campus_now(now)
    filters = _validate_filters(campus_location=campus_location, category=category,
        min_price=min_price, max_price=max_price, pickup_date=pickup_date,
        restaurant_id=restaurant_id, now=local_now)
    now_time = local_now.time().replace(tzinfo=None)
    valid_window = or_(
        FoodListing.pickup_date > local_now.date(),
        and_(FoodListing.pickup_date == local_now.date(), FoodListing.pickup_end_time > now_time),
    )
    query = db.query(FoodListing, RestaurantProfile).join(
        RestaurantProfile, RestaurantProfile.id == FoodListing.restaurant_id,
    ).filter(
        FoodListing.status.in_(("published", "available")),
        FoodListing.available_quantity > 0,
        FoodListing.pickup_date.is_not(None),
        valid_window,
        RestaurantProfile.approval_status == "approved",
        FoodListing.food_safety_information.is_not(None),
        func.length(func.trim(FoodListing.food_safety_information)) > 0,
    )
    if filters["campus_location"]:
        query = query.filter(RestaurantProfile.campus_location.ilike(f"%{filters['campus_location']}%"))
    if filters["category"]:
        query = query.filter(func.lower(FoodListing.category) == filters["category"])
    if filters["min_price"] is not None:
        query = query.filter(FoodListing.discounted_price >= filters["min_price"])
    if filters["max_price"] is not None:
        query = query.filter(FoodListing.discounted_price <= filters["max_price"])
    if filters["pickup_date"] is not None:
        query = query.filter(FoodListing.pickup_date == filters["pickup_date"])
    if filters["restaurant_id"] is not None:
        query = query.filter(FoodListing.restaurant_id == filters["restaurant_id"])

    total_eligible = query.order_by(None).count()
    rows = query.order_by(FoodListing.pickup_date.asc(), FoodListing.pickup_end_time.asc(), FoodListing.id.asc()).limit(CANDIDATE_LIMIT).all()
    profile = _student_profile(db, student_id)
    candidates = []
    for listing, restaurant in rows:
        # SQL criteria and Python deadline use the same campus timezone rule.
        window = pickup_window_datetimes(listing.pickup_date, listing.pickup_start_time, listing.pickup_end_time)
        if window is None or window[1] <= local_now:
            continue
        try:
            regular = float(listing.regular_price)
            discounted = float(listing.discounted_price)
        except (TypeError, ValueError, OverflowError):
            continue
        if not (regular >= 0 and discounted >= 0 and regular < float("inf") and discounted < float("inf") and discounted <= regular):
            continue
        discount = (regular - discounted) / regular * 100 if regular > 0 else 0.0
        candidates.append({
            "listing_id": listing.id, "food_name": listing.food_name,
            "description": listing.description, "category": listing.category,
            "image_url": listing.image_url, "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.restaurant_name,
            "campus_location": restaurant.campus_location,
            "regular_price": listing.regular_price,
            "discounted_price": listing.discounted_price,
            "discount_percentage": round(max(0.0, min(100.0, discount)), 2),
            "available_quantity": listing.available_quantity,
            "pickup_date": listing.pickup_date,
            "pickup_start_time": listing.pickup_start_time,
            "pickup_end_time": listing.pickup_end_time,
            "pickup_deadline": window[1],
        })

    # Do not apply sparse personal history as though it were a stable profile.
    scoring_profile = profile if profile.sufficient_history else StudentPreferenceProfile()
    ranked = score_recommendations(profile=scoring_profile, candidates=candidates, now=local_now, filters=filters)
    total = len(ranked)
    page = ranked[offset:offset + limit]
    strategy = "personalized" if profile.sufficient_history else "cold_start"
    content_method = next((row["content_method"] for row in ranked), "none")
    recommendations = [{key: value for key, value in row.items() if key not in ("pickup_deadline", "content_method")} for row in page]
    return {
        "strategy": strategy,
        "total_eligible": total_eligible,
        "total_ranked": total,
        "limit": limit,
        "offset": offset,
        "returned": len(recommendations),
        "candidate_limit": CANDIDATE_LIMIT,
        "candidate_count": len(candidates),
        "sufficient_booking_history": profile.sufficient_history,
        "ranking_method": content_method,
        "recommendation_timestamp": local_now,
        "recommendations": recommendations,
    }
