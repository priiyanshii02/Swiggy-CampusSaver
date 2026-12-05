from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.ml.dynamic_pricing import PricingInputError
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.pricing import PricingRecommendationResponse
from app.services.pricing_service import get_pricing_recommendation

router = APIRouter(prefix="/ai/pricing", tags=["Dynamic Pricing"])
PricingAccess = Depends(require_role(UserRole.RESTAURANT_PARTNER, UserRole.ADMIN))


@router.get("/recommendation/{listing_id}", response_model=PricingRecommendationResponse)
def pricing_recommendation(listing_id: int = Path(gt=0), current_user: User = PricingAccess,
                           db: Session = Depends(get_db)):
    query = db.query(FoodListing).join(RestaurantProfile).filter(FoodListing.id == listing_id)
    if current_user.role != UserRole.ADMIN.value:
        query = query.filter(RestaurantProfile.owner_user_id == current_user.id)
    listing = query.first()
    if listing is None:
        raise HTTPException(status_code=404, detail="Food listing not found")
    try:
        return get_pricing_recommendation(listing=listing, db=db)
    except PricingInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
