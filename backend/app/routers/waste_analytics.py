from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.waste_analytics import WasteAnalyticsResponse, WasteTrendsResponse
from app.services.waste_analytics_service import (
    get_platform_waste_analytics,
    get_restaurant_waste_analytics,
    get_waste_trends,
)

router = APIRouter(prefix="/ai/analytics/waste", tags=["Food Waste Analytics"])
AdminOnly = Depends(require_role(UserRole.ADMIN))
PartnerOrAdmin = Depends(require_role(UserRole.RESTAURANT_PARTNER, UserRole.ADMIN))
GroupBy = Query(default=None, pattern="^(daily|weekly|monthly)$")


def _analytics_error(exc: ValueError):
    raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/summary", response_model=WasteAnalyticsResponse)
def platform_waste_summary(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    group_by: str | None = GroupBy,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    try:
        return get_platform_waste_analytics(db, start_date=start_date, end_date=end_date,
            group_by=group_by, limit=limit, offset=offset)
    except ValueError as exc:
        _analytics_error(exc)


@router.get("/restaurants/{restaurant_id}", response_model=WasteAnalyticsResponse)
def restaurant_waste_summary(
    restaurant_id: int = Path(gt=0),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    group_by: str | None = GroupBy,
    current_user: User = PartnerOrAdmin,
    db: Session = Depends(get_db),
):
    restaurant_query = db.query(RestaurantProfile).filter(RestaurantProfile.id == restaurant_id)
    if current_user.role != UserRole.ADMIN.value:
        restaurant_query = restaurant_query.filter(RestaurantProfile.owner_user_id == current_user.id)
    if restaurant_query.first() is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    try:
        return get_restaurant_waste_analytics(db, restaurant_id, start_date=start_date,
            end_date=end_date, group_by=group_by)
    except ValueError as exc:
        _analytics_error(exc)


@router.get("/trends", response_model=WasteTrendsResponse)
def platform_waste_trends(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    group_by: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    restaurant_id: int | None = Query(default=None, gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    if restaurant_id is not None and db.query(RestaurantProfile.id).filter(RestaurantProfile.id == restaurant_id).first() is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    try:
        return get_waste_trends(db, start_date=start_date, end_date=end_date,
            group_by=group_by, restaurant_id=restaurant_id)
    except ValueError as exc:
        _analytics_error(exc)


@router.get("/restaurants/{restaurant_id}/trends", response_model=WasteTrendsResponse)
def restaurant_waste_trends(
    restaurant_id: int = Path(gt=0),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    group_by: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    current_user: User = PartnerOrAdmin,
    db: Session = Depends(get_db),
):
    restaurant_query = db.query(RestaurantProfile).filter(RestaurantProfile.id == restaurant_id)
    if current_user.role != UserRole.ADMIN.value:
        restaurant_query = restaurant_query.filter(RestaurantProfile.owner_user_id == current_user.id)
    if restaurant_query.first() is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    try:
        return get_waste_trends(db, start_date=start_date, end_date=end_date,
            group_by=group_by, restaurant_id=restaurant_id)
    except ValueError as exc:
        _analytics_error(exc)
