from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.event import CampusEvent
from app.models.event_order import EventOrder
from app.models.quotation import RestaurantQuotation
from app.models.quotation_request import QuotationRequest
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.campus import (
    EventOrderView,
    EventOrderStatusUpdate,
    QuotationRequestCreate,
    QuotationRequestResponse,
    QuotationStatusUpdate,
    RestaurantQuotationCreate,
    RestaurantQuotationResponse,
    RestaurantQuotationView,
    RestaurantDirectoryItem,
)


router = APIRouter(tags=["Bulk Quotations"])
OrganizerOnly = Depends(require_role(UserRole.EVENT_ORGANIZER))
RestaurantOnly = Depends(require_role(UserRole.RESTAURANT_PARTNER))
QuotationParticipant = Depends(
    require_role(UserRole.EVENT_ORGANIZER, UserRole.RESTAURANT_PARTNER)
)
RequestStatus = Literal[
    "requested",
    "submitted",
    "under_review",
    "accepted",
    "rejected",
    "withdrawn",
    "expired",
]


def _get_partner_restaurant(db: Session, user: User) -> RestaurantProfile:
    restaurant = (
        db.query(RestaurantProfile)
        .filter(RestaurantProfile.owner_user_id == user.id)
        .first()
    )
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restaurant profile not found",
        )
    return restaurant


def _get_owned_event(
    db: Session,
    event_id: int,
    organizer: User,
    *,
    lock: bool = False,
) -> CampusEvent:
    query = db.query(CampusEvent).filter(
        CampusEvent.id == event_id,
        CampusEvent.organizer_id == organizer.id,
    )
    if lock:
        query = query.with_for_update()
    event = query.first()
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus event not found",
        )
    return event


def _get_quotation_request(
    db: Session,
    request_id: int,
    *,
    restaurant_id: int | None = None,
    lock: bool = False,
) -> QuotationRequest:
    query = db.query(QuotationRequest).filter(
        QuotationRequest.id == request_id
    )
    if restaurant_id is not None:
        query = query.filter(QuotationRequest.restaurant_id == restaurant_id)
    if lock:
        query = query.with_for_update()
    quotation_request = query.first()
    if quotation_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation request not found",
        )
    return quotation_request


def _get_accessible_quotation(
    db: Session,
    quotation_id: int,
    user: User,
    *,
    lock: bool = False,
) -> RestaurantQuotation:
    query = db.query(RestaurantQuotation).filter(
        RestaurantQuotation.id == quotation_id
    )
    if lock:
        query = query.with_for_update()
    quotation = query.first()
    if quotation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation not found",
        )

    owns_event = quotation.event.organizer_id == user.id
    owns_restaurant = quotation.restaurant.owner_user_id == user.id
    if not owns_event and not owns_restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation not found",
        )
    return quotation


def _request_view(quotation_request: QuotationRequest) -> dict:
    fields = QuotationRequestResponse.model_fields
    values = {
        name: getattr(quotation_request, name)
        for name in fields
        if name not in {"event_name", "restaurant_name"}
    }
    values["event_name"] = quotation_request.event.event_name
    values["restaurant_name"] = quotation_request.restaurant.restaurant_name
    return QuotationRequestResponse.model_validate(values).model_dump()


def _quotation_view(quotation: RestaurantQuotation) -> dict:
    payload = RestaurantQuotationResponse.model_validate(
        quotation
    ).model_dump()
    payload["restaurant_name"] = quotation.restaurant.restaurant_name
    return payload


def _order_view(order: EventOrder) -> dict:
    payload = {
        name: getattr(order, name)
        for name in EventOrderView.model_fields
        if name not in {"event_name", "restaurant_name"}
    }
    payload["event_name"] = order.event.event_name
    payload["restaurant_name"] = order.restaurant.restaurant_name
    return EventOrderView.model_validate(payload).model_dump()


@router.post(
    "/api/events/{event_id}/quotation-requests",
    response_model=list[QuotationRequestResponse],
    status_code=status.HTTP_201_CREATED,
)
def create_quotation_requests(
    request_data: QuotationRequestCreate,
    event_id: int = Path(gt=0),
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    event = _get_owned_event(db, event_id, current_user, lock=True)
    if event.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quotation requests can only be sent for open events",
        )
    if event.event_date < date.today():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Past events cannot receive quotation requests",
        )
    if db.query(EventOrder.id).filter(EventOrder.event_id == event.id).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This event already has an accepted quotation",
        )

    restaurants = (
        db.query(RestaurantProfile)
        .filter(
            RestaurantProfile.id.in_(request_data.restaurant_ids),
            RestaurantProfile.approval_status == "approved",
        )
        .all()
    )
    restaurant_by_id = {restaurant.id: restaurant for restaurant in restaurants}
    if len(restaurant_by_id) != len(request_data.restaurant_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more approved restaurants could not be found",
        )

    food_requirements = request_data.food_requirements or event.food_requirements
    if not food_requirements.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Food requirements cannot be blank",
        )
    attendees = request_data.number_of_attendees or event.expected_attendees
    requests = [
        QuotationRequest(
            event_id=event.id,
            organizer_id=current_user.id,
            restaurant_id=restaurant.id,
            food_requirements=food_requirements,
            required_quantities=request_data.required_quantities,
            number_of_attendees=attendees,
            dietary_preferences=(
                request_data.dietary_preferences
                if request_data.dietary_preferences is not None
                else event.dietary_preferences
            ),
            fulfillment_type=request_data.fulfillment_type,
            fulfillment_details=request_data.fulfillment_details,
            event_date=event.event_date,
            start_time=event.start_time,
            end_time=event.end_time,
            venue=event.venue,
            campus_location=event.campus_location,
            budget=(
                request_data.budget
                if request_data.budget is not None
                else event.budget
            ),
            additional_instructions=(
                request_data.additional_instructions
                if request_data.additional_instructions is not None
                else event.special_instructions
            ),
        )
        for restaurant in restaurant_by_id.values()
    ]
    db.add_all(requests)
    db.commit()
    for quotation_request in requests:
        db.refresh(quotation_request)
    return [_request_view(item) for item in requests]


@router.get(
    "/api/events/{event_id}/quotations",
    response_model=list[RestaurantQuotationView],
)
def get_event_quotations(
    event_id: int = Path(gt=0),
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    _get_owned_event(db, event_id, current_user)
    quotations = (
        db.query(RestaurantQuotation)
        .filter(RestaurantQuotation.event_id == event_id)
        .order_by(
            RestaurantQuotation.submission_date.asc(),
            RestaurantQuotation.id.asc(),
        )
        .all()
    )
    return [_quotation_view(item) for item in quotations]


@router.get(
    "/api/restaurant/directory",
    response_model=list[RestaurantDirectoryItem],
)
def get_restaurant_directory(
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    restaurants = (
        db.query(RestaurantProfile)
        .filter(RestaurantProfile.approval_status == "approved")
        .order_by(
            RestaurantProfile.restaurant_name.asc(),
            RestaurantProfile.id.asc(),
        )
        .all()
    )
    return restaurants


@router.get(
    "/api/restaurant/quotation-requests",
    response_model=list[QuotationRequestResponse],
)
def get_restaurant_quotation_requests(
    request_status: RequestStatus | None = Query(default=None, alias="status"),
    current_user: User = RestaurantOnly,
    db: Session = Depends(get_db),
):
    restaurant = _get_partner_restaurant(db, current_user)
    query = db.query(QuotationRequest).filter(
        QuotationRequest.restaurant_id == restaurant.id
    )
    if request_status is not None:
        query = query.filter(QuotationRequest.status == request_status)
    requests = query.order_by(
        QuotationRequest.created_at.desc(),
        QuotationRequest.id.desc(),
    ).all()
    return [_request_view(item) for item in requests]


@router.post(
    "/api/quotation-requests/{request_id}/quotations",
    response_model=RestaurantQuotationResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_quotation(
    quotation_data: RestaurantQuotationCreate,
    request_id: int = Path(gt=0),
    current_user: User = RestaurantOnly,
    db: Session = Depends(get_db),
):
    restaurant = _get_partner_restaurant(db, current_user)
    if restaurant.approval_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only approved restaurants can submit quotations",
        )
    quotation_request = _get_quotation_request(
        db,
        request_id,
        restaurant_id=restaurant.id,
        lock=True,
    )
    if quotation_request.status != "requested":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This quotation request is no longer accepting offers",
        )
    if quotation_request.event_date < date.today():
        quotation_request.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This quotation request has expired",
        )

    quotation = RestaurantQuotation(
        request_id=quotation_request.id,
        event_id=quotation_request.event_id,
        restaurant_id=restaurant.id,
        status="submitted",
        **quotation_data.model_dump(),
    )
    quotation_request.status = "submitted"
    db.add(quotation)
    db.commit()
    db.refresh(quotation)
    return quotation


@router.get(
    "/api/restaurant/quotations",
    response_model=list[RestaurantQuotationView],
)
def get_restaurant_quotations(
    quote_status: Literal[
        "submitted",
        "under_review",
        "accepted",
        "rejected",
        "withdrawn",
        "expired",
    ]
    | None = Query(default=None, alias="status"),
    current_user: User = RestaurantOnly,
    db: Session = Depends(get_db),
):
    restaurant = _get_partner_restaurant(db, current_user)
    query = db.query(RestaurantQuotation).filter(
        RestaurantQuotation.restaurant_id == restaurant.id
    )
    if quote_status is not None:
        query = query.filter(RestaurantQuotation.status == quote_status)
    quotations = query.order_by(
        RestaurantQuotation.submission_date.desc(),
        RestaurantQuotation.id.desc(),
    ).all()
    return [_quotation_view(item) for item in quotations]


@router.get(
    "/api/quotations/{quotation_id}",
    response_model=RestaurantQuotationView,
)
def get_quotation(
    quotation_id: int = Path(gt=0),
    current_user: User = QuotationParticipant,
    db: Session = Depends(get_db),
):
    return _quotation_view(
        _get_accessible_quotation(db, quotation_id, current_user)
    )


@router.patch(
    "/api/quotations/{quotation_id}/status",
    response_model=RestaurantQuotationView,
)
def update_quotation_status(
    status_update: QuotationStatusUpdate,
    quotation_id: int = Path(gt=0),
    current_user: User = QuotationParticipant,
    db: Session = Depends(get_db),
):
    quotation = _get_accessible_quotation(
        db,
        quotation_id,
        current_user,
        lock=True,
    )
    if quotation.request is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Legacy quotations cannot be changed through this workflow",
        )
    if current_user.role == UserRole.RESTAURANT_PARTNER.value:
        if (
            quotation.restaurant.owner_user_id != current_user.id
            or status_update.status != "withdrawn"
            or quotation.status not in {"submitted", "under_review"}
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This quotation cannot be withdrawn",
            )
        quotation.status = "withdrawn"
        quotation.request.status = "withdrawn"
    else:
        if quotation.event.organizer_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Quotation not found",
            )
        allowed = {
            "submitted": {"under_review", "rejected"},
            "under_review": {"rejected"},
        }
        if status_update.status not in allowed.get(quotation.status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Quotation status cannot transition from "
                    f"'{quotation.status}' to '{status_update.status}'"
                ),
            )
        quotation.status = status_update.status
        quotation.request.status = status_update.status
    db.commit()
    db.refresh(quotation)
    return _quotation_view(quotation)


@router.post(
    "/api/quotations/{quotation_id}/accept",
    response_model=EventOrderView,
    status_code=status.HTTP_201_CREATED,
)
def accept_quotation(
    quotation_id: int = Path(gt=0),
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    quotation = _get_accessible_quotation(
        db,
        quotation_id,
        current_user,
    )
    event = _get_owned_event(
        db,
        quotation.event_id,
        current_user,
        lock=True,
    )
    quotation = (
        db.query(RestaurantQuotation)
        .filter(RestaurantQuotation.id == quotation_id)
        .with_for_update()
        .first()
    )
    if quotation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quotation not found",
        )
    if quotation.request is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Legacy quotations cannot be accepted for new event orders",
        )
    if event.status not in {"open", "confirmed"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quotations can only be accepted for open or confirmed events",
        )
    if quotation.status not in {"submitted", "under_review"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This quotation is not eligible for acceptance",
        )
    now = datetime.now().astimezone()
    if quotation.valid_until is not None:
        valid_until = quotation.valid_until
        if valid_until.tzinfo is None:
            valid_until = valid_until.replace(tzinfo=now.tzinfo)
        if valid_until <= now:
            quotation.status = "expired"
            quotation.request.status = "expired"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This quotation has expired",
            )
    if quotation.quoted_amount > quotation.request.budget:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quotation exceeds the event request budget",
        )
    if (
        db.query(EventOrder.id)
        .filter(EventOrder.event_id == event.id)
        .first()
        is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An event quotation has already been accepted",
        )

    quotation.status = "accepted"
    quotation.request.status = "accepted"
    order = EventOrder(
        event_id=event.id,
        request_id=quotation.request_id,
        accepted_quotation_id=quotation.id,
        restaurant_id=quotation.restaurant_id,
        total_amount=quotation.quoted_amount,
        status="confirmed",
    )
    db.add(order)
    for other_quotation in (
        db.query(RestaurantQuotation)
        .filter(
            RestaurantQuotation.event_id == event.id,
            RestaurantQuotation.id != quotation.id,
            RestaurantQuotation.status.in_(("submitted", "under_review")),
        )
        .with_for_update()
        .all()
    ):
        other_quotation.status = "rejected"
        if other_quotation.request is not None:
            other_quotation.request.status = "rejected"
    for other_request in (
        db.query(QuotationRequest)
        .filter(
            QuotationRequest.event_id == event.id,
            QuotationRequest.id != quotation.request_id,
            QuotationRequest.status == "requested",
        )
        .with_for_update()
        .all()
    ):
        other_request.status = "rejected"

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if (
            db.query(EventOrder.id)
            .filter(EventOrder.event_id == event.id)
            .first()
            is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An event quotation has already been accepted",
            )
        raise
    db.refresh(order)
    return _order_view(order)


@router.get(
    "/api/events/{event_id}/order",
    response_model=EventOrderView,
)
def get_event_order(
    event_id: int = Path(gt=0),
    current_user: User = OrganizerOnly,
    db: Session = Depends(get_db),
):
    _get_owned_event(db, event_id, current_user)
    order = (
        db.query(EventOrder)
        .filter(EventOrder.event_id == event_id)
        .first()
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No event order has been accepted",
        )
    return _order_view(order)


@router.get(
    "/api/restaurant/event-orders",
    response_model=list[EventOrderView],
)
def get_restaurant_event_orders(
    current_user: User = RestaurantOnly,
    db: Session = Depends(get_db),
):
    restaurant = _get_partner_restaurant(db, current_user)
    orders = (
        db.query(EventOrder)
        .filter(EventOrder.restaurant_id == restaurant.id)
        .order_by(EventOrder.created_at.desc(), EventOrder.id.desc())
        .all()
    )
    return [_order_view(order) for order in orders]


@router.get(
    "/api/event-orders/{order_id}",
    response_model=EventOrderView,
)
def get_event_order_details(
    order_id: int = Path(gt=0),
    current_user: User = QuotationParticipant,
    db: Session = Depends(get_db),
):
    order = db.query(EventOrder).filter(EventOrder.id == order_id).first()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event order not found",
        )
    if (
        order.event.organizer_id != current_user.id
        and order.restaurant.owner_user_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event order not found",
        )
    return _order_view(order)


@router.patch(
    "/api/event-orders/{order_id}/status",
    response_model=EventOrderView,
)
def update_event_order_status(
    status_update: EventOrderStatusUpdate,
    order_id: int = Path(gt=0),
    current_user: User = QuotationParticipant,
    db: Session = Depends(get_db),
):
    order = (
        db.query(EventOrder)
        .filter(EventOrder.id == order_id)
        .with_for_update()
        .first()
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event order not found",
        )
    is_organizer = order.event.organizer_id == current_user.id
    is_restaurant = order.restaurant.owner_user_id == current_user.id
    if not is_organizer and not is_restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event order not found",
        )

    next_status = status_update.status
    if is_organizer:
        allowed = order.status == "confirmed" and next_status == "cancelled"
    else:
        allowed = next_status == {
            "confirmed": "preparing",
            "preparing": "ready",
            "ready": "completed",
        }.get(order.status)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Event order status cannot transition from "
                f"'{order.status}' to '{next_status}'"
            ),
        )
    order.status = next_status
    db.commit()
    db.refresh(order)
    return _order_view(order)
