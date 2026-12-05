from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.ml.demand_forecasting import InsufficientDemandHistory
from app.ml.model_registry import ModelUnavailableError
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.demand import DemandForecastResponse, DemandModelInfo
from app.services.demand_service import forecast_demand, get_model_info

router = APIRouter(prefix="/ai/demand", tags=["Demand Forecasting"])
ForecastAccess = Depends(require_role(UserRole.RESTAURANT_PARTNER, UserRole.ADMIN))


def _authorized_restaurant(db: Session, user: User, restaurant_id: int) -> RestaurantProfile:
    profile = db.query(RestaurantProfile).filter(RestaurantProfile.id == restaurant_id).first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if user.role != UserRole.ADMIN.value and profile.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="You cannot access forecasts for this restaurant")
    return profile


def _raise_service_error(exc: Exception) -> None:
    if isinstance(exc, ModelUnavailableError):
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if isinstance(exc, InsufficientDemandHistory):
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    raise exc


@router.get("/forecast", response_model=DemandForecastResponse)
def demand_forecast(
    restaurant_id: int = Query(gt=0),
    start_date: date = Query(),
    horizon: int = Query(default=7, ge=1, le=30),
    source: Literal["actual", "synthetic"] = Query(default="actual"),
    current_user: User = ForecastAccess,
    db: Session = Depends(get_db),
):
    _authorized_restaurant(db, current_user, restaurant_id)
    try:
        return forecast_demand(restaurant_id=restaurant_id, start_date=start_date, horizon=horizon, source=source, db=db)
    except (ModelUnavailableError, InsufficientDemandHistory, ValueError) as exc:
        _raise_service_error(exc)


@router.get("/model-info", response_model=DemandModelInfo)
def demand_model_info(
    restaurant_id: int = Query(gt=0),
    source: Literal["actual", "synthetic"] = Query(default="actual"),
    current_user: User = ForecastAccess,
    db: Session = Depends(get_db),
):
    _authorized_restaurant(db, current_user, restaurant_id)
    try:
        return get_model_info(source)
    except ModelUnavailableError as exc:
        _raise_service_error(exc)

