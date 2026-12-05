from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.user import User
from app.schemas.recommendation import StudentRecommendationResponse
from app.services.recommendation_service import get_student_recommendations

router = APIRouter(prefix="/ai/recommendations", tags=["Student Recommendations"])
StudentAccess = Depends(require_role(UserRole.STUDENT))


@router.get("/student", response_model=StudentRecommendationResponse)
def student_recommendations(
    campus_location: str | None = Query(default=None, min_length=1, max_length=150),
    category: str | None = Query(default=None, min_length=1, max_length=80),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    pickup_date: date | None = Query(default=None),
    restaurant_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10000),
    current_user: User = StudentAccess,
    db: Session = Depends(get_db),
):
    try:
        return get_student_recommendations(
            student_id=current_user.id,
            db=db,
            campus_location=campus_location,
            category=category,
            min_price=min_price,
            max_price=max_price,
            pickup_date=pickup_date,
            restaurant_id=restaurant_id,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
