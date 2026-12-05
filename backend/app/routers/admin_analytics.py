from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.admin_analytics import (
    AdminEventsAnalyticsResponse,
    AdminModelsResponse,
    AdminOverviewResponse,
    AdminRestaurantBreakdownResponse,
    AdminTrendsResponse,
)
from app.services.admin_analytics_service import (
    get_admin_events,
    get_admin_overview,
    get_admin_restaurants,
    get_admin_trends,
)
from app.services.model_monitoring_service import get_model_monitoring

router = APIRouter(prefix="/ai/analytics/admin", tags=["Admin Analytics"])
AdminOnly = Depends(require_role(UserRole.ADMIN))


def _invalid_range(exc: ValueError):
    raise HTTPException(status_code=422, detail=str(exc)) from exc


def _restaurant_exists(db: Session, restaurant_id: int | None):
    if restaurant_id is not None and db.query(RestaurantProfile.id).filter(
        RestaurantProfile.id == restaurant_id,
    ).first() is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_analytics_overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    try:
        return get_admin_overview(db, start_date=start_date, end_date=end_date)
    except ValueError as exc:
        _invalid_range(exc)


@router.get("/trends", response_model=AdminTrendsResponse)
def admin_analytics_trends(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    group_by: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    restaurant_id: int | None = Query(default=None, gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    _restaurant_exists(db, restaurant_id)
    try:
        return get_admin_trends(db, start_date=start_date, end_date=end_date,
            group_by=group_by, restaurant_id=restaurant_id)
    except ValueError as exc:
        _invalid_range(exc)


@router.get("/restaurants", response_model=AdminRestaurantBreakdownResponse)
def admin_restaurant_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    restaurant_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    _restaurant_exists(db, restaurant_id)
    try:
        return get_admin_restaurants(db, start_date=start_date, end_date=end_date,
            restaurant_id=restaurant_id, limit=limit, offset=offset)
    except ValueError as exc:
        _invalid_range(exc)


@router.get("/events", response_model=AdminEventsAnalyticsResponse)
def admin_event_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    group_by: str | None = Query(default=None, pattern="^(daily|weekly|monthly)$"),
    restaurant_id: int | None = Query(default=None, gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    _restaurant_exists(db, restaurant_id)
    try:
        return get_admin_events(db, start_date=start_date, end_date=end_date,
            group_by=group_by, restaurant_id=restaurant_id)
    except ValueError as exc:
        _invalid_range(exc)


@router.get("/models", response_model=AdminModelsResponse)
def admin_model_monitoring(current_user: User = AdminOnly):
    return get_model_monitoring()
