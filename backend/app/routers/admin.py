from datetime import date
from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_role
from app.core.roles import UserRole
from app.database.connection import get_db
from app.models.admin_audit import AdminAuditLog
from app.models.booking import Booking
from app.models.event import CampusEvent
from app.models.listing import FoodListing
from app.models.quotation import RestaurantQuotation
from app.models.report import IssueReport
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogListResponse,
    AdminBookingListResponse,
    AdminDashboardResponse,
    AdminEventListResponse,
    AdminListingListResponse,
    AdminListingStatusUpdate,
    AdminReportListResponse,
    AdminReportStatusUpdate,
    AdminStatusUpdate,
    AdminUserListResponse,
)
from app.schemas.campus import IssueReportCreate


router = APIRouter(prefix="/api/admin", tags=["Admin Management"])
AdminOnly = Depends(require_role(UserRole.ADMIN))
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100


def _pagination(page: int, page_size: int, total_records: int) -> dict:
    if page < 1:
        raise HTTPException(status_code=422, detail="page must be at least 1")
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise HTTPException(
            status_code=422,
            detail=f"page_size must be between 1 and {MAX_PAGE_SIZE}",
        )
    return {
        "page": page,
        "page_size": page_size,
        "total_records": total_records,
        "total_pages": ceil(total_records / page_size) if total_records else 0,
    }


def _audit(
    db: Session,
    admin: User,
    action_type: str,
    target_entity: str,
    target_entity_id: int | None,
    description: str,
) -> None:
    db.add(
        AdminAuditLog(
            admin_id=admin.id,
            action_type=action_type,
            target_entity=target_entity,
            target_entity_id=target_entity_id,
            description=description,
        )
    )


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    today = date.today()
    return {
        "total_users": db.query(func.count(User.id)).scalar() or 0,
        "total_students": db.query(func.count(User.id))
        .filter(User.role == "student")
        .scalar() or 0,
        "total_restaurant_partners": db.query(func.count(User.id))
        .filter(User.role == "restaurant_partner")
        .scalar() or 0,
        "total_event_organizers": db.query(func.count(User.id))
        .filter(User.role == "event_organizer")
        .scalar() or 0,
        "total_food_listings": db.query(func.count(FoodListing.id)).scalar() or 0,
        "published_listings": db.query(func.count(FoodListing.id))
        .filter(FoodListing.status.in_(("published", "available")))
        .scalar() or 0,
        "paused_listings": db.query(func.count(FoodListing.id))
        .filter(FoodListing.status == "paused")
        .scalar() or 0,
        "total_bookings": db.query(func.count(Booking.id)).scalar() or 0,
        "pending_bookings": db.query(func.count(Booking.id))
        .filter(Booking.status.in_(("pending", "confirmed")))
        .scalar() or 0,
        "completed_bookings": db.query(func.count(Booking.id))
        .filter(Booking.status == "completed")
        .scalar() or 0,
        "total_campus_events": db.query(func.count(CampusEvent.id)).scalar() or 0,
        "upcoming_events": db.query(func.count(CampusEvent.id))
        .filter(
            CampusEvent.event_date >= today,
            CampusEvent.status.notin_(("completed", "cancelled")),
        )
        .scalar() or 0,
        "total_quotations": db.query(func.count(RestaurantQuotation.id)).scalar() or 0,
        "pending_reports": db.query(func.count(IssueReport.id))
        .filter(IssueReport.status.in_(("pending", "under_review")))
        .scalar() or 0,
    }


@router.get("/users", response_model=AdminUserListResponse)
def get_admin_users(
    q: str | None = Query(default=None, max_length=150),
    role: str | None = Query(default=None),
    account_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    if role is not None and role not in {
        "student",
        "restaurant_partner",
        "event_organizer",
        "admin",
    }:
        raise HTTPException(status_code=422, detail="Invalid user role")
    if account_status is not None and account_status not in {"active", "inactive"}:
        raise HTTPException(status_code=422, detail="Invalid account status")

    query = db.query(User)
    if q is not None and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(User.full_name.ilike(term), User.email.ilike(term))
        )
    if role is not None:
        query = query.filter(User.role == role)
    if account_status == "active":
        query = query.filter(User.is_active.is_(True))
    elif account_status == "inactive":
        query = query.filter(User.is_active.is_(False))

    total = query.count()
    users = (
        query.order_by(User.created_at.desc(), User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = []
    for user in users:
        restaurant = user.restaurant_profile
        items.append({
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "restaurant_profile": (
                {
                    "id": restaurant.id,
                    "restaurant_name": restaurant.restaurant_name,
                    "approval_status": restaurant.approval_status,
                }
                if restaurant is not None
                else None
            ),
        })
    return {
        "items": items,
        "pagination": _pagination(page, page_size, total),
    }


@router.get("/users/{user_id}")
def get_admin_user(
    user_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    restaurant = user.restaurant_profile
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "restaurant_profile": (
            {
                "id": restaurant.id,
                "restaurant_name": restaurant.restaurant_name,
                "address": restaurant.address,
                "campus_location": restaurant.campus_location,
                "contact_information": restaurant.contact_information,
                "approval_status": restaurant.approval_status,
            }
            if restaurant is not None
            else None
        ),
    }


@router.patch("/users/{user_id}/status")
def update_admin_user_status(
    status_update: AdminStatusUpdate,
    user_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).with_for_update().first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(
            status_code=409,
            detail="Administrators cannot deactivate or reactivate their own account",
        )
    if user.role == "admin" and status_update.is_active is False:
        raise HTTPException(
            status_code=409,
            detail="Other admin accounts cannot be deactivated",
        )
    if user.is_active == status_update.is_active:
        raise HTTPException(
            status_code=409,
            detail="Account status is already set to this value",
        )
    user.is_active = status_update.is_active
    _audit(
        db,
        current_user,
        "account_status_changed",
        "user",
        user.id,
        (
            f"Changed account status for user {user.id} "
            f"to {'active' if status_update.is_active else 'inactive'}"
        ),
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Account status could not be changed")
    db.refresh(user)
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
    }


@router.get("/listings", response_model=AdminListingListResponse)
def get_admin_listings(
    q: str | None = Query(default=None, max_length=150),
    restaurant_id: int | None = Query(default=None, gt=0),
    category: str | None = Query(default=None, max_length=80),
    listing_status: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    query = db.query(FoodListing)
    if q is not None and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(FoodListing.food_name.ilike(term))
    if restaurant_id is not None:
        query = query.filter(FoodListing.restaurant_id == restaurant_id)
    if category is not None and category.strip():
        query = query.filter(FoodListing.category.ilike(f"%{category.strip()}%"))
    if listing_status is not None:
        query = query.filter(FoodListing.status == listing_status)

    total = query.count()
    listings = (
        query.order_by(FoodListing.updated_at.desc(), FoodListing.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": listing.id,
            "restaurant_id": listing.restaurant_id,
            "restaurant_name": listing.restaurant.restaurant_name,
            "food_name": listing.food_name,
            "category": listing.category,
            "available_quantity": listing.available_quantity,
            "regular_price": listing.regular_price,
            "discounted_price": listing.discounted_price,
            "location": listing.location,
            "status": listing.status,
            "created_at": listing.created_at,
            "updated_at": listing.updated_at,
        }
        for listing in listings
    ]
    return {
        "items": items,
        "pagination": _pagination(page, page_size, total),
    }


@router.get("/listings/{listing_id}")
def get_admin_listing(
    listing_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    listing = db.query(FoodListing).filter(FoodListing.id == listing_id).first()
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return {
        "id": listing.id,
        "restaurant_id": listing.restaurant_id,
        "restaurant_name": listing.restaurant.restaurant_name,
        "food_name": listing.food_name,
        "description": listing.description,
        "category": listing.category,
        "available_quantity": listing.available_quantity,
        "regular_price": listing.regular_price,
        "discounted_price": listing.discounted_price,
        "pickup_start_time": listing.pickup_start_time.isoformat(),
        "pickup_end_time": listing.pickup_end_time.isoformat(),
        "location": listing.location,
        "food_safety_information": listing.food_safety_information,
        "status": listing.status,
        "created_at": listing.created_at,
        "updated_at": listing.updated_at,
    }


@router.patch("/listings/{listing_id}/status")
def update_admin_listing_status(
    status_update: AdminListingStatusUpdate,
    listing_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    listing = db.query(FoodListing).filter(FoodListing.id == listing_id).with_for_update().first()
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.status == status_update.status:
        raise HTTPException(status_code=409, detail="Listing is already in this status")
    if status_update.status == "paused" and listing.status in {"removed", "cancelled", "expired"}:
        raise HTTPException(status_code=409, detail="This listing cannot be paused")
    listing.status = status_update.status
    _audit(
        db,
        current_user,
        "listing_moderation",
        "food_listing",
        listing.id,
        status_update.reason or f"Changed listing status to {status_update.status}",
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Listing status could not be changed")
    db.refresh(listing)
    return {"id": listing.id, "status": listing.status}


@router.get("/bookings", response_model=AdminBookingListResponse)
def get_admin_bookings(
    booking_id: int | None = Query(default=None, gt=0),
    student_id: int | None = Query(default=None, gt=0),
    booking_status: str | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from cannot be after date_to")
    query = db.query(Booking)
    if booking_id is not None:
        query = query.filter(Booking.id == booking_id)
    if student_id is not None:
        query = query.filter(Booking.student_id == student_id)
    if booking_status is not None:
        query = query.filter(Booking.status == booking_status)
    if date_from is not None:
        query = query.filter(func.date(Booking.booking_date) >= date_from)
    if date_to is not None:
        query = query.filter(func.date(Booking.booking_date) <= date_to)

    total = query.count()
    bookings = (
        query.order_by(Booking.booking_date.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": booking.id,
            "student_id": booking.student_id,
            "student_name": booking.student.full_name,
            "listing_id": booking.listing_id,
            "food_name": booking.listing.food_name,
            "restaurant_name": booking.listing.restaurant.restaurant_name,
            "quantity": booking.quantity,
            "unit_price": booking.unit_price,
            "total_amount": booking.total_amount,
            "status": booking.status,
            "booking_date": booking.booking_date,
            "pickup_information": booking.pickup_information,
        }
        for booking in bookings
    ]
    return {
        "items": items,
        "pagination": _pagination(page, page_size, total),
    }


@router.get("/bookings/{booking_id}")
def get_admin_booking(
    booking_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return {
        "id": booking.id,
        "student_id": booking.student_id,
        "student_name": booking.student.full_name,
        "student_email": booking.student.email,
        "listing_id": booking.listing_id,
        "food_name": booking.listing.food_name,
        "restaurant_name": booking.listing.restaurant.restaurant_name,
        "quantity": booking.quantity,
        "unit_price": booking.unit_price,
        "total_amount": booking.total_amount,
        "status": booking.status,
        "booking_date": booking.booking_date,
        "pickup_information": booking.pickup_information,
    }


@router.get("/events", response_model=AdminEventListResponse)
def get_admin_events(
    q: str | None = Query(default=None, max_length=150),
    event_status: str | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    organizer_id: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from cannot be after date_to")
    query = db.query(CampusEvent)
    if q is not None and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                CampusEvent.event_name.ilike(term),
                CampusEvent.venue.ilike(term),
                CampusEvent.campus_location.ilike(term),
            )
        )
    if event_status is not None:
        query = query.filter(CampusEvent.status == event_status)
    if date_from is not None:
        query = query.filter(CampusEvent.event_date >= date_from)
    if date_to is not None:
        query = query.filter(CampusEvent.event_date <= date_to)
    if organizer_id is not None:
        query = query.filter(CampusEvent.organizer_id == organizer_id)

    total = query.count()
    events = (
        query.order_by(CampusEvent.event_date.asc(), CampusEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": event.id,
            "organizer_id": event.organizer_id,
            "organizer_name": event.organizer.full_name,
            "event_name": event.event_name,
            "event_date": event.event_date,
            "start_time": event.start_time.isoformat(),
            "end_time": event.end_time.isoformat(),
            "venue": event.venue,
            "campus_location": event.campus_location,
            "expected_attendees": event.expected_attendees,
            "budget": event.budget,
            "status": event.status,
            "created_at": event.created_at,
        }
        for event in events
    ]
    return {
        "items": items,
        "pagination": _pagination(page, page_size, total),
    }


@router.get("/events/{event_id}")
def get_admin_event(
    event_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    event = db.query(CampusEvent).filter(CampusEvent.id == event_id).first()
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return {
        "id": event.id,
        "organizer_id": event.organizer_id,
        "organizer_name": event.organizer.full_name,
        "organizer_email": event.organizer.email,
        "event_name": event.event_name,
        "description": event.description,
        "event_date": event.event_date,
        "start_time": event.start_time.isoformat(),
        "end_time": event.end_time.isoformat(),
        "venue": event.venue,
        "campus_location": event.campus_location,
        "expected_attendees": event.expected_attendees,
        "food_requirements": event.food_requirements,
        "dietary_preferences": event.dietary_preferences,
        "special_instructions": event.special_instructions,
        "budget": event.budget,
        "status": event.status,
        "created_at": event.created_at,
        "updated_at": event.updated_at,
    }


@router.get("/reports", response_model=AdminReportListResponse)
def get_admin_reports(
    report_status: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    if report_status is not None and report_status not in {
        "pending",
        "under_review",
        "resolved",
        "rejected",
    }:
        raise HTTPException(status_code=422, detail="Invalid report status")
    query = db.query(IssueReport)
    if report_status is not None:
        query = query.filter(IssueReport.status == report_status)
    total = query.count()
    reports = (
        query.order_by(IssueReport.created_at.desc(), IssueReport.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": report.id,
            "reported_by": report.reported_by,
            "reporter_name": report.reporter.full_name,
            "related_listing_id": report.related_listing_id,
            "related_booking_id": report.related_booking_id,
            "related_user_id": report.related_user_id,
            "related_event_id": report.related_event_id,
            "description": report.description,
            "admin_notes": report.admin_notes,
            "status": report.status,
            "created_at": report.created_at,
            "updated_at": report.updated_at,
        }
        for report in reports
    ]
    return {
        "items": items,
        "pagination": _pagination(page, page_size, total),
    }


@router.get("/reports/{report_id}")
def get_admin_report(
    report_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    report = db.query(IssueReport).filter(IssueReport.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": report.id,
        "reported_by": report.reported_by,
        "reporter_name": report.reporter.full_name,
        "related_listing_id": report.related_listing_id,
        "related_booking_id": report.related_booking_id,
        "related_user_id": report.related_user_id,
        "related_event_id": report.related_event_id,
        "description": report.description,
        "admin_notes": report.admin_notes,
        "status": report.status,
        "created_at": report.created_at,
        "updated_at": report.updated_at,
    }


@router.patch("/reports/{report_id}/status")
def update_admin_report_status(
    status_update: AdminReportStatusUpdate,
    report_id: int = Path(gt=0),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    report = db.query(IssueReport).filter(IssueReport.id == report_id).with_for_update().first()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    allowed = {
        "pending": {"under_review", "resolved", "rejected"},
        "under_review": {"resolved", "rejected", "pending"},
        "resolved": set(),
        "rejected": set(),
    }
    if status_update.status not in allowed.get(report.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Report status cannot transition from '{report.status}'",
        )
    report.status = status_update.status
    if status_update.admin_notes is not None:
        report.admin_notes = status_update.admin_notes
    _audit(
        db,
        current_user,
        "report_resolution",
        "issue_report",
        report.id,
        (
            status_update.admin_notes
            or f"Changed report status to {status_update.status}"
        ),
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Report status could not be changed")
    db.refresh(report)
    return {
        "id": report.id,
        "status": report.status,
        "admin_notes": report.admin_notes,
        "updated_at": report.updated_at,
    }


@router.get("/audit-logs", response_model=AdminAuditLogListResponse)
def get_admin_audit_logs(
    action_type: str | None = Query(default=None, max_length=80),
    target_entity: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    current_user: User = AdminOnly,
    db: Session = Depends(get_db),
):
    query = db.query(AdminAuditLog)
    if action_type:
        query = query.filter(AdminAuditLog.action_type == action_type)
    if target_entity:
        query = query.filter(AdminAuditLog.target_entity == target_entity)
    total = query.count()
    logs = (
        query.order_by(AdminAuditLog.created_at.desc(), AdminAuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": log.id,
            "admin_id": log.admin_id,
            "admin_name": log.admin.full_name,
            "action_type": log.action_type,
            "target_entity": log.target_entity,
            "target_entity_id": log.target_entity_id,
            "description": log.description,
            "created_at": log.created_at,
        }
        for log in logs
    ]
    return {
        "items": items,
        "pagination": _pagination(page, page_size, total),
    }
