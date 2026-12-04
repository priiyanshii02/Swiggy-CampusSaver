from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.event import CampusEvent
from app.models.user import User
from app.schemas.campus import (
    CampusEventCreate,
    CampusEventResponse,
    CampusEventStatusUpdate,
    CampusEventUpdate,
)


router = APIRouter(prefix="/api/events", tags=["Campus Events"])

EventManager = Depends(
    require_role(UserRole.EVENT_ORGANIZER, UserRole.ADMIN)
)
OrganizerOnly = Depends(require_role(UserRole.EVENT_ORGANIZER))
EventStatusFilter = Literal[
    "draft",
    "open",
    "confirmed",
    "completed",
    "cancelled",
]
ALLOWED_STATUS_TRANSITIONS = {
    "draft": {"open", "cancelled"},
    "open": {"confirmed", "cancelled"},
    "confirmed": {"completed", "cancelled"},
}
CANCELLABLE_EVENT_STATUSES = {"draft", "open", "confirmed"}


def _get_manageable_event(
    db: Session,
    event_id: int,
    current_user: User,
    *,
    lock: bool = False,
) -> CampusEvent:
    query = db.query(CampusEvent).filter(CampusEvent.id == event_id)
    if current_user.role != UserRole.ADMIN.value:
        query = query.filter(CampusEvent.organizer_id == current_user.id)
    if lock:
        query = query.with_for_update()
    event = query.first()
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus event not found",
        )
    return event


def _cancel_event(event: CampusEvent) -> CampusEvent:
    if event.status not in CANCELLABLE_EVENT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An event with status '{event.status}' cannot be cancelled",
        )
    event.status = "cancelled"
    return event


@router.post(
    "",
    response_model=CampusEventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    event_data: CampusEventCreate,
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    event = CampusEvent(
        organizer_id=current_user.id,
        status="draft",
        **event_data.model_dump(),
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.get("", response_model=list[CampusEventResponse])
def get_events(
    q: str | None = Query(default=None, max_length=100),
    event_status: EventStatusFilter | None = Query(default=None, alias="status"),
    current_user: User = EventManager,
    db: Session = Depends(get_db),
):
    query = db.query(CampusEvent)
    if current_user.role != UserRole.ADMIN.value:
        query = query.filter(CampusEvent.organizer_id == current_user.id)
    if event_status is not None:
        query = query.filter(CampusEvent.status == event_status)
    if q is not None and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                CampusEvent.event_name.ilike(term),
                CampusEvent.description.ilike(term),
                CampusEvent.venue.ilike(term),
                CampusEvent.campus_location.ilike(term),
                CampusEvent.food_requirements.ilike(term),
            )
        )
    return query.order_by(
        CampusEvent.event_date.asc(),
        CampusEvent.start_time.asc(),
        CampusEvent.id.desc(),
    ).all()


@router.get("/{event_id}", response_model=CampusEventResponse)
def get_event(
    event_id: int = Path(gt=0),
    current_user: User = EventManager,
    db: Session = Depends(get_db),
):
    return _get_manageable_event(db, event_id, current_user)


@router.put("/{event_id}", response_model=CampusEventResponse)
def update_event(
    event_data: CampusEventUpdate,
    event_id: int = Path(gt=0),
    current_user: User = EventManager,
    db: Session = Depends(get_db),
):
    event = _get_manageable_event(db, event_id, current_user, lock=True)
    if event.status not in {"draft", "open"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft or open events can be edited",
        )
    for field_name, value in event_data.model_dump().items():
        setattr(event, field_name, value)
    db.commit()
    db.refresh(event)
    return event


@router.patch("/{event_id}/status", response_model=CampusEventResponse)
def update_event_status(
    status_update: CampusEventStatusUpdate,
    event_id: int = Path(gt=0),
    current_user: User = EventManager,
    db: Session = Depends(get_db),
):
    event = _get_manageable_event(db, event_id, current_user, lock=True)
    allowed = ALLOWED_STATUS_TRANSITIONS.get(event.status, set())
    if status_update.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Event status cannot transition from '{event.status}' "
                f"to '{status_update.status}'"
            ),
        )
    event.status = status_update.status
    db.commit()
    db.refresh(event)
    return event


@router.delete("/{event_id}", response_model=CampusEventResponse)
def delete_event(
    event_id: int = Path(gt=0),
    current_user: User = EventManager,
    db: Session = Depends(get_db),
):
    event = _get_manageable_event(db, event_id, current_user, lock=True)
    _cancel_event(event)
    db.commit()
    db.refresh(event)
    return event
