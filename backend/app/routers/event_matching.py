from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.user import User
from app.schemas.event_matching import EventRestaurantMatchesResponse
from app.services.event_matching_service import get_event_restaurant_matches

router = APIRouter(prefix="/ai/events", tags=["Event Restaurant Matching"])
OrganizerOnly = Depends(require_role(UserRole.EVENT_ORGANIZER))


@router.get("/{event_id}/restaurant-matches", response_model=EventRestaurantMatchesResponse)
def event_restaurant_matches(
    event_id: int = Path(gt=0),
    campus_location: str | None = Query(default=None, min_length=1, max_length=150),
    restaurant_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10000),
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    return get_event_restaurant_matches(
        event_id=event_id,
        organizer_id=current_user.id,
        db=db,
        campus_location=campus_location,
        restaurant_id=restaurant_id,
        limit=limit,
        offset=offset,
    )
