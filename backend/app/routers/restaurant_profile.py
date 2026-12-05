from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.campus import MyRestaurantProfileResponse

router = APIRouter(prefix="/api/restaurant", tags=["Restaurant Profile"])


@router.get("/profile", response_model=MyRestaurantProfileResponse)
def get_my_restaurant_profile(
    current_user: User = Depends(require_role(UserRole.RESTAURANT_PARTNER)),
    db: Session = Depends(get_db),
):
    profile = db.query(RestaurantProfile).filter(RestaurantProfile.owner_user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=404, detail="Restaurant profile not found")
    return {"restaurant_id": profile.id, "restaurant_name": profile.restaurant_name,
            "campus_location": profile.campus_location, "approval_status": profile.approval_status}
