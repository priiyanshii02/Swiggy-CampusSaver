"""Read-only administrator dashboard aggregations over operational records."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.models.admin_audit import AdminAuditLog
from app.models.booking import Booking
from app.models.event import CampusEvent
from app.models.event_order import EventOrder
from app.models.listing import FoodListing
from app.models.quotation import RestaurantQuotation
from app.models.quotation_request import QuotationRequest
from app.models.report import IssueReport
from app.models.restaurant import RestaurantProfile
from app.models.user import User
from app.services.analytics_dates import analytics_date_range, local_period, validate_grouping
from app.services.model_monitoring_service import get_model_monitoring
from app.services.pickup_schedule import LOCAL_TZ, campus_now
from app.services.waste_analytics_service import (
    get_platform_waste_analytics, get_restaurant_waste_analytics, get_waste_trends,
)

USER_ROLES = ("student", "restaurant_partner", "event_organizer", "admin")
RESTAURANT_STATUSES = ("approved", "pending", "rejected", "suspended")
LISTING_STATUSES = ("draft", "published", "available", "paused", "sold_out", "removed", "expired", "cancelled")
BOOKING_STATUSES = ("pending", "confirmed", "ready_for_pickup", "completed", "cancelled", "no_show")
EVENT_STATUSES = ("draft", "open", "confirmed", "completed", "cancelled")
QUOTE_STATUSES = ("submitted", "under_review", "accepted", "rejected", "withdrawn", "expired")
REQUEST_STATUSES = ("requested", "submitted", "under_review", "accepted", "rejected", "withdrawn", "expired")
ORDER_STATUSES = ("confirmed", "preparing", "ready", "completed", "cancelled")
ZERO = Decimal("0.00")


def _context(start_date: date | None, end_date: date | None, now: datetime | None):
    start, end, start_at, end_at = analytics_date_range(start_date, end_date, now=now)
    return start, end, start_at, end_at, campus_now(now)


def _int(value: Any) -> int:
    return int(value or 0)


def _money(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _group_counts(query, key, expected: tuple[str, ...]):
    result = {value: 0 for value in expected}
    for value, count in query.all():
        result[str(value)] = _int(count)
    return result


def _date_count(db: Session, model, column, start_at, end_at, *filters) -> int:
    query = db.query(func.count(model.id)).filter(column >= start_at, column < end_at, *filters)
    return _int(query.scalar())


def _role_totals(db: Session):
    return _group_counts(db.query(User.role, func.count(User.id)).group_by(User.role), User.role, USER_ROLES)


def _user_analytics(db: Session, start_at, end_at):
    roles = _role_totals(db)
    active_counts = {"active": 0, "disabled": 0}
    for value, count in db.query(User.is_active, func.count(User.id)).group_by(User.is_active).all():
        active_counts["active" if value else "disabled"] = _int(count)
    return {
        "current_registered_users": sum(roles.values()),
        "current_users_by_role": roles,
        "new_registrations_in_range": _date_count(db, User, User.created_at, start_at, end_at),
        "registration_trend_timestamp": "users.created_at",
        "account_status_current": active_counts,
        "active_user_activity_metrics": None,
        "active_user_activity_status": "unavailable_no_login_or_activity_telemetry",
    }


def _restaurant_statuses(db: Session):
    return _group_counts(db.query(RestaurantProfile.approval_status, func.count(RestaurantProfile.id)).group_by(
        RestaurantProfile.approval_status), RestaurantProfile.approval_status, RESTAURANT_STATUSES)


def _listing_statuses(db: Session):
    return _group_counts(db.query(FoodListing.status, func.count(FoodListing.id)).group_by(
        FoodListing.status), FoodListing.status, LISTING_STATUSES)


def _booking_statuses(db: Session, start_at=None, end_at=None, restaurant_id: int | None = None):
    query = db.query(Booking.status, func.count(Booking.id)).join(FoodListing, Booking.listing_id == FoodListing.id).group_by(Booking.status)
    if start_at is not None:
        query = query.filter(Booking.booking_date >= start_at, Booking.booking_date < end_at)
    if restaurant_id is not None:
        query = query.filter(FoodListing.restaurant_id == restaurant_id)
    return _group_counts(query, Booking.status, BOOKING_STATUSES)


def _event_statuses(db: Session, start_at=None, end_at=None):
    query = db.query(CampusEvent.status, func.count(CampusEvent.id)).group_by(CampusEvent.status)
    if start_at is not None:
        query = query.filter(CampusEvent.created_at >= start_at, CampusEvent.created_at < end_at)
    return _group_counts(query, CampusEvent.status, EVENT_STATUSES)


def _quotation_statuses(db: Session, start_at=None, end_at=None):
    query = db.query(RestaurantQuotation.status, func.count(RestaurantQuotation.id)).group_by(RestaurantQuotation.status)
    if start_at is not None:
        query = query.filter(RestaurantQuotation.submission_date >= start_at, RestaurantQuotation.submission_date < end_at)
    return _group_counts(query, RestaurantQuotation.status, QUOTE_STATUSES)


def _request_statuses(db: Session, start_at=None, end_at=None):
    query = db.query(QuotationRequest.status, func.count(QuotationRequest.id)).group_by(QuotationRequest.status)
    if start_at is not None:
        query = query.filter(QuotationRequest.created_at >= start_at, QuotationRequest.created_at < end_at)
    return _group_counts(query, QuotationRequest.status, REQUEST_STATUSES)


def _order_statuses(db: Session, start_at=None, end_at=None):
    query = db.query(EventOrder.status, func.count(EventOrder.id)).group_by(EventOrder.status)
    if start_at is not None:
        query = query.filter(EventOrder.created_at >= start_at, EventOrder.created_at < end_at)
    return _group_counts(query, EventOrder.status, ORDER_STATUSES)


def _listing_current(db: Session, start_at, end_at, now: datetime):
    statuses = _listing_statuses(db)
    categories = db.query(FoodListing.category, func.count(FoodListing.id)).group_by(FoodListing.category).order_by(
        func.count(FoodListing.id).desc(), FoodListing.category.asc()).limit(20).all()
    local_time = now.timetz().replace(tzinfo=None)
    elapsed = or_(FoodListing.pickup_date < now.date(),
        (FoodListing.pickup_date == now.date()) & (FoodListing.pickup_end_time <= local_time))
    valid_pickup = db.query(func.count(FoodListing.id)).filter(
        FoodListing.pickup_date.is_not(None), FoodListing.pickup_start_time < FoodListing.pickup_end_time).scalar()
    missing_pickup = db.query(func.count(FoodListing.id)).filter(FoodListing.pickup_date.is_(None)).scalar()
    return {
        "current_total_listings": _int(db.query(func.count(FoodListing.id)).scalar()),
        "listings_created_in_range": _date_count(db, FoodListing, FoodListing.created_at, start_at, end_at),
        "creation_timestamp": "food_listings.created_at",
        "current_status_distribution": statuses,
        "current_published_listings": statuses.get("published", 0) + statuses.get("available", 0),
        "current_draft_listings": statuses.get("draft", 0),
        "current_paused_listings": statuses.get("paused", 0),
        "current_sold_out_listings": statuses.get("sold_out", 0),
        "current_removed_listings": statuses.get("removed", 0),
        "stored_expired_status_listings": statuses.get("expired", 0),
        "current_pickup_windows_elapsed": _int(db.query(func.count(FoodListing.id)).filter(
            FoodListing.pickup_date.is_not(None), elapsed).scalar()),
        "valid_pickup_date_and_time_count": _int(valid_pickup),
        "missing_pickup_date_count": _int(missing_pickup),
        "current_available_quantity_units": _int(db.query(func.coalesce(func.sum(FoodListing.available_quantity), 0)).scalar()),
        "category_distribution_top_20": [{"category": category, "listing_count": _int(count)} for category, count in categories],
        "expiration_note": "Stored expired status and elapsed pickup-window count are separate, overlapping indicators.",
    }


def _booking_analytics(db: Session, start_at, end_at, restaurant_id: int | None = None):
    current = _booking_statuses(db, restaurant_id=restaurant_id)
    period = _booking_statuses(db, start_at, end_at, restaurant_id)
    count = sum(period.values())
    qty_query = db.query(
        func.coalesce(func.sum(Booking.quantity), 0),
        func.coalesce(func.sum(case((Booking.status == "completed", Booking.total_amount), else_=0)), 0),
    ).join(FoodListing, Booking.listing_id == FoodListing.id).filter(Booking.booking_date >= start_at, Booking.booking_date < end_at)
    if restaurant_id is not None:
        qty_query = qty_query.filter(FoodListing.restaurant_id == restaurant_id)
    quantity, completed_value = qty_query.one()
    total_bookings = _int(count)
    total_quantity = _int(quantity)
    completed_count = period.get("completed", 0)
    return {
        "current_total_booking_count": sum(current.values()),
        "current_status_distribution_all_bookings": current,
        "booking_count_in_range": total_bookings,
        "total_booked_quantity_in_range_units": total_quantity,
        "booking_date_basis": "bookings.booking_date; date cohort by creation time, status is current",
        "status_distribution_in_range_current_status": period,
        "pending_bookings_in_range": period.get("pending", 0),
        "confirmed_bookings_in_range": period.get("confirmed", 0),
        "ready_for_pickup_bookings_in_range": period.get("ready_for_pickup", 0),
        "completed_bookings_in_range": period.get("completed", 0),
        "cancelled_bookings_in_range": period.get("cancelled", 0),
        "no_show_bookings_in_range": period.get("no_show", 0),
        "average_booking_quantity_units": round(total_quantity / total_bookings, 4) if total_bookings else None,
        "completed_booking_value_in_range": _money(completed_value),
        "average_completed_booking_value_in_range": _money(completed_value / completed_count) if completed_count else None,
        "completed_value_status_basis": "Current completed status among bookings created in the selected range; not a completion-time measure.",
        "undefined_rates": {"completed_booking_rate": None, "reason": "No completion timestamp or historical status snapshot is stored."},
    }


def _schedule_trend(db: Session, start: date, end: date, group_by: str):
    grouped = defaultdict(lambda: {"event_count": 0, "expected_attendees": 0})
    rows = db.query(CampusEvent.event_date, func.count(CampusEvent.id),
        func.coalesce(func.sum(CampusEvent.expected_attendees), 0)).filter(
            CampusEvent.event_date >= start, CampusEvent.event_date <= end,
        ).group_by(CampusEvent.event_date).all()
    for event_date, count, attendees in rows:
        period = local_period(datetime.combine(event_date, time.min, LOCAL_TZ), group_by)
        grouped[period]["event_count"] += _int(count)
        grouped[period]["expected_attendees"] += _int(attendees)
    return [{"period_start": period, **values} for period, values in sorted(grouped.items())]


def _event_analytics(db: Session, start_at, end_at, now: datetime,
                     group_by: str | None = None):
    all_status = _event_statuses(db)
    created_status = _event_statuses(db, start_at, end_at)
    all_aggregate = db.query(func.count(CampusEvent.id), func.coalesce(func.sum(CampusEvent.expected_attendees), 0),
        func.coalesce(func.sum(CampusEvent.budget), 0), func.avg(CampusEvent.budget)).one()
    count, attendees, budget, average = all_aggregate
    created_aggregate = db.query(func.count(CampusEvent.id), func.coalesce(func.sum(CampusEvent.expected_attendees), 0),
        func.coalesce(func.sum(CampusEvent.budget), 0)).filter(
            CampusEvent.created_at >= start_at, CampusEvent.created_at < end_at).one()
    upcoming = _int(db.query(func.count(CampusEvent.id)).filter(
        CampusEvent.event_date >= now.date(), CampusEvent.status.notin_(("completed", "cancelled"))).scalar())
    events = {
        "current_total_event_count": _int(count),
        "events_created_in_range": _int(created_aggregate[0]),
        "creation_status_distribution_current": created_status,
        "current_event_status_distribution": all_status,
        "upcoming_events_by_scheduled_date": upcoming,
        "completed_event_count_current_status": all_status.get("completed", 0),
        "cancelled_event_count_current_status": all_status.get("cancelled", 0),
        "total_expected_attendees_current_events": _int(attendees),
        "total_declared_event_budget_current_events": _money(budget),
        "average_declared_event_budget_current_events": _money(average) if average is not None else None,
        "expected_attendees_in_created_cohort": _int(created_aggregate[1]),
        "declared_budget_in_created_cohort": _money(created_aggregate[2]),
        "event_creation_timestamp": "campus_events.created_at",
        "event_schedule_basis": "campus_events.event_date; expected attendees are not actual attendance and declared budgets are not expenditure.",
    }
    if group_by:
        local_start = start_at.astimezone(LOCAL_TZ).date()
        local_end = (end_at.astimezone(LOCAL_TZ) - timedelta(days=1)).date()
        events["scheduled_event_trends"] = _schedule_trend(db, local_start, local_end, group_by)
        events["scheduled_event_trend_basis"] = "event_date with expected attendee sums; this is not event creation activity."
    return events


def _quote_order_analytics(db: Session, start_at, end_at, restaurant_id: int | None = None):
    request_current = _request_statuses(db)
    request_period = _request_statuses(db, start_at, end_at)
    quote_current_query = db.query(RestaurantQuotation.status, func.count(RestaurantQuotation.id)).group_by(RestaurantQuotation.status)
    quote_period_query = db.query(RestaurantQuotation.status, func.count(RestaurantQuotation.id)).filter(
        RestaurantQuotation.submission_date >= start_at, RestaurantQuotation.submission_date < end_at).group_by(RestaurantQuotation.status)
    event_order_current_query = db.query(EventOrder.status, func.count(EventOrder.id)).group_by(EventOrder.status)
    event_order_period_query = db.query(EventOrder.status, func.count(EventOrder.id)).filter(
        EventOrder.created_at >= start_at, EventOrder.created_at < end_at).group_by(EventOrder.status)
    if restaurant_id is not None:
        quote_current_query = quote_current_query.filter(RestaurantQuotation.restaurant_id == restaurant_id)
        quote_period_query = quote_period_query.filter(RestaurantQuotation.restaurant_id == restaurant_id)
        event_order_current_query = event_order_current_query.filter(EventOrder.restaurant_id == restaurant_id)
        event_order_period_query = event_order_period_query.filter(EventOrder.restaurant_id == restaurant_id)
        request_current = _group_counts(db.query(QuotationRequest.status, func.count(QuotationRequest.id)).filter(
            QuotationRequest.restaurant_id == restaurant_id).group_by(QuotationRequest.status), QuotationRequest.status, REQUEST_STATUSES)
        request_period = _group_counts(db.query(QuotationRequest.status, func.count(QuotationRequest.id)).filter(
            QuotationRequest.restaurant_id == restaurant_id, QuotationRequest.created_at >= start_at,
            QuotationRequest.created_at < end_at).group_by(QuotationRequest.status), QuotationRequest.status, REQUEST_STATUSES)
    quote_current = _group_counts(quote_current_query, RestaurantQuotation.status, QUOTE_STATUSES)
    quote_period = _group_counts(quote_period_query, RestaurantQuotation.status, QUOTE_STATUSES)
    orders_current = _group_counts(event_order_current_query, EventOrder.status, ORDER_STATUSES)
    orders_period = _group_counts(event_order_period_query, EventOrder.status, ORDER_STATUSES)
    order_value_query = db.query(func.coalesce(func.sum(EventOrder.total_amount), 0)).filter(EventOrder.status == "completed")
    period_value_query = order_value_query.filter(EventOrder.created_at >= start_at, EventOrder.created_at < end_at)
    if restaurant_id is not None:
        order_value_query = order_value_query.filter(EventOrder.restaurant_id == restaurant_id)
        period_value_query = period_value_query.filter(EventOrder.restaurant_id == restaurant_id)
    return {
        "quotation_requests": {
            "current_total": sum(request_current.values()),
            "created_in_range": sum(request_period.values()),
            "status_distribution_current": request_current,
            "status_distribution_created_cohort_current_status": request_period,
            "open_requests_not_yet_quoted_current": request_current.get("requested", 0),
            "timestamp_basis": "quotation_requests.created_at",
        },
        "quotations": {
            "current_total": sum(quote_current.values()),
            "submitted_in_range": sum(quote_period.values()),
            "status_distribution_current": quote_current,
            "status_distribution_submission_cohort_current_status": quote_period,
            "pending_quotations_current": quote_current.get("submitted", 0) + quote_current.get("under_review", 0),
            "timestamp_basis": "restaurant_quotations.submission_date",
            "accepted_quotation_count_is_not_event_order_count": True,
        },
        "event_orders": {
            "current_total": sum(orders_current.values()),
            "created_in_range": sum(orders_period.values()),
            "status_distribution_current": orders_current,
            "status_distribution_created_cohort_current_status": orders_period,
            "completed_order_count_current": orders_current.get("completed", 0),
            "completed_order_value_current": _money(order_value_query.scalar()),
            "completed_order_count_in_created_cohort": orders_period.get("completed", 0),
            "completed_order_value_in_created_cohort": _money(period_value_query.scalar()),
            "created_cohort_value_basis": "event_orders.created_at with current completed status; no completion timestamp exists.",
        },
    }


def _financial_analytics(booking_metrics: dict, order_metrics: dict, waste_metrics: dict | None = None):
    booking_value = (waste_metrics or {}).get("completed_booking_value", booking_metrics["completed_booking_value_in_range"])
    order_value = order_metrics["event_orders"]["completed_order_value_in_created_cohort"]
    return {
        "completed_student_booking_value": booking_value,
        "student_expenditure_on_completed_bookings": booking_value,
        "average_completed_student_booking_value": (waste_metrics or {}).get(
            "average_completed_booking_value", booking_metrics.get("average_completed_booking_value_in_range")),
        "completed_event_order_value_in_created_cohort": order_value,
        "combined_completed_transaction_value_in_creation_cohorts": booking_value + order_value,
        "combined_value_basis": "Disjoint Booking and EventOrder tables, same selected timestamp interval, current completed statuses, and shared application currency convention.",
        "verified_revenue_or_payment_settlement": False,
        "verified_historical_student_savings": None,
        "currency_assumption": "Application shared currency convention; no explicit currency code or settlement records are stored.",
    }


def _operational_indicators(db: Session, now: datetime, models: dict, waste_quality: dict, start_at, end_at):
    local_time = now.timetz().replace(tzinfo=None)
    expired = or_(FoodListing.pickup_date < now.date(),
        (FoodListing.pickup_date == now.date()) & (FoodListing.pickup_end_time <= local_time))
    reserved_sum = func.coalesce(func.sum(case((Booking.status.in_(("pending", "confirmed", "ready_for_pickup")), Booking.quantity), else_=0)), 0)
    expired_reservations = db.query(func.count(func.distinct(FoodListing.id)), reserved_sum).join(
        Booking, Booking.listing_id == FoodListing.id,
    ).filter(FoodListing.pickup_date.is_not(None), expired,
        Booking.status.in_(("pending", "confirmed", "ready_for_pickup"))).one()
    reports = _group_counts(db.query(IssueReport.status, func.count(IssueReport.id)).group_by(IssueReport.status),
        IssueReport.status, ("pending", "under_review", "resolved", "rejected"))
    missing_actual = sum(1 for model in models["models"]
        if model["model_name"] in {"demand_forecasting", "surplus_quantity_prediction"}
        and model["dataset_source"] == "actual" and model["availability_status"] != "available")
    return {
        "pending_restaurant_approvals_current": _restaurant_statuses(db).get("pending", 0),
        "open_reports_current": reports.get("pending", 0) + reports.get("under_review", 0),
        "report_status_distribution_current": reports,
        "unresolved_report_count_current": reports.get("pending", 0) + reports.get("under_review", 0),
        "listings_missing_pickup_date_current": _int(db.query(func.count(FoodListing.id)).filter(FoodListing.pickup_date.is_(None)).scalar()),
        "expired_listings_with_unresolved_reservations_current": _int(expired_reservations[0]),
        "expired_unresolved_reservation_units_current": _int(expired_reservations[1]),
        "actual_demand_or_surplus_model_artifacts_unavailable": missing_actual,
        "inventory_data_quality_for_selected_pickup_cohort": waste_quality,
        "admin_audit_entries_in_range": _date_count(db, AdminAuditLog, AdminAuditLog.created_at, start_at, end_at),
        "indicators_are_read_only": True,
    }


def get_admin_overview(db: Session, *, start_date: date | None = None, end_date: date | None = None,
                       now: datetime | None = None):
    start, end, start_at, end_at, local_now = _context(start_date, end_date, now)
    users = _user_analytics(db, start_at, end_at)
    restaurant_statuses = _restaurant_statuses(db)
    listings = _listing_current(db, start_at, end_at, local_now)
    bookings = _booking_analytics(db, start_at, end_at)
    events = _event_analytics(db, start_at, end_at, local_now)
    quotes = _quote_order_analytics(db, start_at, end_at)
    waste = get_platform_waste_analytics(db, start_date=start, end_date=end, limit=1, now=local_now)
    models = get_model_monitoring()
    profile_total = _int(db.query(func.count(RestaurantProfile.id)).scalar())
    restaurant_data = {
        "current_total_profiles": profile_total,
        "current_approval_status_distribution": restaurant_statuses,
        "approved_profiles": restaurant_statuses.get("approved", 0),
        "pending_profiles": restaurant_statuses.get("pending", 0),
        "rejected_profiles": restaurant_statuses.get("rejected", 0),
        "suspended_profiles": restaurant_statuses.get("suspended", 0),
        "new_profiles_in_range": _date_count(db, RestaurantProfile, RestaurantProfile.created_at, start_at, end_at),
        "registration_timestamp": "restaurant_profiles.created_at",
        "restaurants_with_published_listings_current": _int(db.query(func.count(func.distinct(RestaurantProfile.id))).join(
            FoodListing, FoodListing.restaurant_id == RestaurantProfile.id).filter(FoodListing.status.in_(("published", "available"))).scalar()),
        "restaurants_with_booking_activity_in_range": _int(db.query(func.count(func.distinct(FoodListing.restaurant_id))).join(
            Booking, Booking.listing_id == FoodListing.id).filter(Booking.booking_date >= start_at, Booking.booking_date < end_at).scalar()),
        "restaurants_with_completed_bookings_in_range": _int(db.query(func.count(func.distinct(FoodListing.restaurant_id))).join(
            Booking, Booking.listing_id == FoodListing.id).filter(Booking.booking_date >= start_at, Booking.booking_date < end_at,
                Booking.status == "completed").scalar()),
        "historical_activity_includes_currently_suspended_profiles": True,
    }
    financial = _financial_analytics(bookings, quotes, waste["metrics"])
    return {
        "generated_at": local_now,
        "period": {"start_date": start, "end_date": end, "timezone": "Asia/Kolkata"},
        "current_platform_totals": {"users": users, "restaurants": restaurant_data, "food_listings": listings,
            "bookings": {"current_total_booking_count": bookings["current_total_booking_count"],
                         "current_status_distribution": bookings["current_status_distribution_all_bookings"]},
            "events": {"current_total_event_count": events["current_total_event_count"],
                       "current_status_distribution": events["current_event_status_distribution"]},
            "quotations": {"current_total": quotes["quotations"]["current_total"],
                           "status_distribution": quotes["quotations"]["status_distribution_current"]},
            "event_orders": {"current_total": quotes["event_orders"]["current_total"],
                             "status_distribution": quotes["event_orders"]["status_distribution_current"]}},
        "date_filtered_activity": {"users": users, "restaurants": restaurant_data, "bookings": bookings,
            "events": events, "quotations_and_bulk_orders": quotes},
        "financial_analytics": financial,
        "food_rescue_analytics": waste["metrics"],
        "food_rescue_data_quality": waste["data_quality"],
        "operational_indicators": _operational_indicators(db, local_now, models,
            waste["data_quality"], start_at, end_at),
        "ai_model_status_summary": [{"model_name": model["model_name"], "dataset_source": model["dataset_source"],
            "availability_status": model["availability_status"], "demonstration_only": model["demonstration_only"],
            "operational_readiness": model["operational_readiness"]} for model in models["models"]],
        "metric_definitions": {
            "current_totals": "Current database state regardless of selected date range.",
            "date_filtered_counts": "Record creation or booking timestamp cohorts stated alongside each metric; current status is not historical status.",
            "event_attendance": "Expected attendees only; actual attendance is not recorded.",
            "completed_value": "Stored transaction amount for records currently marked completed; not payment settlement or revenue.",
        },
        "data_quality": {"source": "Operational database records and validated model registry metadata.",
            "synthetic_platform_records_used": False, "model_artifacts_deserialized": False,
            "training_performed": False},
    }


def _period_expr(db: Session, column, group_by: str):
    if db.get_bind().dialect.name == "postgresql":
        postgres_unit = {"daily": "day", "weekly": "week", "monthly": "month"}[group_by]
        return func.date_trunc(postgres_unit, func.timezone("Asia/Kolkata", column))
    return func.date(column, "+05:30")


def _date_dimension_trend(db: Session, model, column, start_at, end_at, group_by: str,
                          *, filters=(), value_column=None, value_filter=None):
    period_expr = _period_expr(db, column, group_by if db.get_bind().dialect.name == "postgresql" else "daily")
    columns = [period_expr.label("period"), func.count(model.id).label("record_count")]
    if value_column is not None:
        columns.append(func.coalesce(func.sum(value_column), 0).label("value_sum"))
    query = db.query(*columns).filter(column >= start_at, column < end_at, *filters).group_by(period_expr)
    if value_filter is not None:
        query = query.filter(value_filter)
    groups: dict[date, dict[str, Any]] = defaultdict(lambda: {"record_count": 0, "value_sum": 0})
    for row in query.all():
        raw_period = row[0]
        period = raw_period.date() if isinstance(raw_period, datetime) else date.fromisoformat(str(raw_period))
        period = local_period(datetime.combine(period, time.min, LOCAL_TZ), group_by) if db.get_bind().dialect.name != "postgresql" else period
        groups[period]["record_count"] += _int(row[1])
        if value_column is not None:
            groups[period]["value_sum"] += row[2]
    return groups


def get_admin_trends(db: Session, *, start_date: date | None = None, end_date: date | None = None,
                     group_by: str = "daily", restaurant_id: int | None = None, now: datetime | None = None):
    validate_grouping(group_by)
    start, end, start_at, end_at, local_now = _context(start_date, end_date, now)
    series = {
        "user_registrations": _date_dimension_trend(db, User, User.created_at, start_at, end_at, group_by),
        "restaurant_registrations": _date_dimension_trend(db, RestaurantProfile, RestaurantProfile.created_at, start_at, end_at, group_by),
        "listing_creation": _date_dimension_trend(db, FoodListing, FoodListing.created_at, start_at, end_at, group_by),
        "booking_creation": _date_dimension_trend(db, Booking, Booking.booking_date, start_at, end_at, group_by),
        "booking_completed_value_current_status": _date_dimension_trend(db, Booking, Booking.booking_date, start_at, end_at, group_by,
            value_column=Booking.total_amount, value_filter=Booking.status == "completed"),
        "event_creation": _date_dimension_trend(db, CampusEvent, CampusEvent.created_at, start_at, end_at, group_by),
        "quotation_submission": _date_dimension_trend(db, RestaurantQuotation, RestaurantQuotation.submission_date, start_at, end_at, group_by),
    }
    if restaurant_id is not None:
        series["listing_creation"] = _date_dimension_trend(db, FoodListing, FoodListing.created_at, start_at, end_at, group_by,
            filters=(FoodListing.restaurant_id == restaurant_id,))
        series["booking_creation"] = _date_dimension_trend(db, Booking, Booking.booking_date, start_at, end_at, group_by,
            filters=(Booking.listing.has(FoodListing.restaurant_id == restaurant_id),))
        series["booking_completed_value_current_status"] = _date_dimension_trend(db, Booking, Booking.booking_date, start_at, end_at, group_by,
            filters=(Booking.listing.has(FoodListing.restaurant_id == restaurant_id),), value_column=Booking.total_amount,
            value_filter=Booking.status == "completed")
        series["quotation_submission"] = _date_dimension_trend(db, RestaurantQuotation, RestaurantQuotation.submission_date,
            start_at, end_at, group_by, filters=(RestaurantQuotation.restaurant_id == restaurant_id,))
    waste = get_waste_trends(db, start_date=start, end_date=end, group_by=group_by,
        restaurant_id=restaurant_id, now=local_now)
    for item in waste["trends"]:
        period = item["period_start"]
        series.setdefault("food_rescue_pickup_date_cohort", {})[period] = {
            "pickup_cohort_listing_count": item.get("pickup_cohort_listing_count"),
            "documented_supply_units": item.get("pickup_cohort_documented_supply_units"),
            "collected_quantity_units_current_status": item.get("pickup_cohort_collected_quantity_units_current_status"),
            "food_rescue_rate": item.get("pickup_cohort_food_rescue_rate"),
            "supply_data_complete": item.get("pickup_cohort_supply_data_complete"),
            "cohort_state": item.get("pickup_cohort_state"),
        }
    periods = sorted(set().union(*(set(values) for values in series.values())))
    trends = []
    for period in periods:
        row: dict[str, Any] = {"period_start": period}
        for name, values in series.items():
            data = values.get(period)
            if name == "food_rescue_pickup_date_cohort":
                row[name] = data
            elif data is None:
                row[name] = None
            elif name == "booking_completed_value_current_status":
                row[name] = {"booking_count": data["record_count"], "completed_value": _money(data["value_sum"])}
            else:
                row[name] = data["record_count"]
        trends.append(row)
    return {
        "generated_at": local_now,
        "period": {"start_date": start, "end_date": end, "group_by": group_by, "timezone": "Asia/Kolkata"},
        "restaurant_id_filter": restaurant_id,
        "data_quality": {"source": "Operational database timestamps; no missing periods are filled with zero.",
            "unknown_or_unobserved_period_values_are_null": True,
            "booking_status_is_current": True,
            "completion_timestamp_available": False,
            "food_rescue_trends_reused_from_module_7": True,
            "synthetic_data_used": False},
        "metric_time_bases": {
            "user_registrations": "users.created_at",
            "restaurant_registrations": "restaurant_profiles.created_at",
            "listing_creation": "food_listings.created_at",
            "booking_creation": "bookings.booking_date; current booking status",
            "booking_completed_value_current_status": "booking_date cohort currently completed; not a completion-date trend",
            "event_creation": "campus_events.created_at",
            "quotation_submission": "restaurant_quotations.submission_date",
            "food_rescue_pickup_date_cohort": "listing pickup_date cohort; supply and completed quantities use Module 7 definitions",
        },
        "trends": trends,
    }


def get_admin_restaurants(db: Session, *, start_date: date | None = None, end_date: date | None = None,
                          restaurant_id: int | None = None, limit: int = 50, offset: int = 0,
                          now: datetime | None = None):
    if limit < 1 or limit > 100 or offset < 0 or offset > 10000:
        raise ValueError("limit must be 1-100 and offset must be 0-10000")
    start, end, start_at, end_at, local_now = _context(start_date, end_date, now)
    query = db.query(RestaurantProfile)
    if restaurant_id is not None:
        query = query.filter(RestaurantProfile.id == restaurant_id)
    total = _int(query.count())
    profiles = query.order_by(RestaurantProfile.restaurant_name.asc(), RestaurantProfile.id.asc()).offset(offset).limit(limit).all()
    ids = [profile.id for profile in profiles]
    listings = {}
    bookings = {}
    event_orders = {}
    if ids:
        for rid, count, published in db.query(FoodListing.restaurant_id, func.count(FoodListing.id),
            func.sum(case((FoodListing.status.in_(("published", "available")), 1), else_=0))).filter(
                FoodListing.restaurant_id.in_(ids)).group_by(FoodListing.restaurant_id).all():
            listings[rid] = {"current_listing_count": _int(count), "current_published_listing_count": _int(published)}
        for rid, count, completed, quantity, value in db.query(
            FoodListing.restaurant_id, func.count(Booking.id),
            func.sum(case((Booking.status == "completed", 1), else_=0)),
            func.sum(case((Booking.status == "completed", Booking.quantity), else_=0)),
            func.sum(case((Booking.status == "completed", Booking.total_amount), else_=0)),
        ).join(Booking, Booking.listing_id == FoodListing.id).filter(
            FoodListing.restaurant_id.in_(ids), Booking.booking_date >= start_at, Booking.booking_date < end_at,
        ).group_by(FoodListing.restaurant_id).all():
            bookings[rid] = {"booking_count_in_range": _int(count), "completed_booking_count_in_range": _int(completed),
                "collected_quantity_units_current_status": _int(quantity), "completed_booking_value_in_range": _money(value)}
        for rid, count, completed, value in db.query(EventOrder.restaurant_id, func.count(EventOrder.id),
            func.sum(case((EventOrder.status == "completed", 1), else_=0)),
            func.sum(case((EventOrder.status == "completed", EventOrder.total_amount), else_=0))).filter(
                EventOrder.restaurant_id.in_(ids), EventOrder.created_at >= start_at, EventOrder.created_at < end_at,
            ).group_by(EventOrder.restaurant_id).all():
            event_orders[rid] = {"event_order_count_in_range": _int(count), "completed_event_order_count_in_range": _int(completed),
                "completed_event_order_value_in_range": _money(value)}
    if restaurant_id is not None and profiles:
        restaurant_waste = get_restaurant_waste_analytics(
            db, restaurant_id, start_date=start, end_date=end, now=local_now,
        )
        waste_by_id = {restaurant_id: {**restaurant_waste["metrics"],
            "data_quality": restaurant_waste["data_quality"]}}
    else:
        waste = get_platform_waste_analytics(db, start_date=start, end_date=end,
            limit=limit, offset=offset, now=local_now)
        waste_by_id = {row["restaurant_id"]: row for row in waste["restaurant_breakdown"]}
    rows = []
    for profile in profiles:
        rows.append({"restaurant_id": profile.id, "restaurant_name": profile.restaurant_name,
            "current_approval_status": profile.approval_status,
            "registration_date": profile.created_at,
            **listings.get(profile.id, {"current_listing_count": 0, "current_published_listing_count": 0}),
            **bookings.get(profile.id, {"booking_count_in_range": 0, "completed_booking_count_in_range": 0,
                "collected_quantity_units_current_status": 0, "completed_booking_value_in_range": ZERO}),
            **event_orders.get(profile.id, {"event_order_count_in_range": 0, "completed_event_order_count_in_range": 0,
                "completed_event_order_value_in_range": ZERO}),
            "food_rescue": waste_by_id.get(profile.id, {"food_rescue_rate": None, "supply_data_complete": False,
                "documented_supply_units_partial": 0, "collected_quantity_units": 0,
                "uncollected_available_stock_units": 0, "expired_unresolved_reservation_units": 0}),
        })
    return {"generated_at": local_now, "period": {"start_date": start, "end_date": end, "timezone": "Asia/Kolkata"},
        "pagination": {"limit": limit, "offset": offset, "total_records": total, "returned": len(rows)},
        "restaurant_activity_basis": "Current approval/listing state plus bookings by booking_date and event orders by created_at with current status.",
        "items": rows}


def get_admin_events(db: Session, *, start_date: date | None = None, end_date: date | None = None,
                     group_by: str | None = None, restaurant_id: int | None = None,
                     now: datetime | None = None):
    start, end, start_at, end_at, local_now = _context(start_date, end_date, now)
    if group_by is not None:
        validate_grouping(group_by)
    events = _event_analytics(db, start_at, end_at, local_now, group_by=group_by)
    quote_orders = _quote_order_analytics(db, start_at, end_at, restaurant_id=restaurant_id)
    orders = quote_orders["event_orders"]
    booking_metrics = _booking_analytics(db, start_at, end_at, restaurant_id)
    waste = (get_restaurant_waste_analytics(db, restaurant_id, start_date=start, end_date=end, now=local_now)
             if restaurant_id is not None else
             get_platform_waste_analytics(db, start_date=start, end_date=end, limit=1, now=local_now))
    return {
        "generated_at": local_now,
        "period": {"start_date": start, "end_date": end, "timezone": "Asia/Kolkata", "group_by": group_by},
        "restaurant_id_filter_applies_to": "student listing bookings, quotation requests, quotations, and event orders; campus event counts remain platform-wide.",
        "events": events,
        "quotation_requests": quote_orders["quotation_requests"],
        "quotations": quote_orders["quotations"],
        "event_orders": orders,
        "financial_summary": _financial_analytics(booking_metrics, quote_orders, waste["metrics"]),
        "data_quality": {"private_quotation_details_returned": False,
            "event_order_value_is_settled_revenue": False,
            "event_order_completion_timestamp_available": False,
            "expected_attendees_are_not_actual_attendance": True,
            "declared_budget_is_not_expenditure": True},
    }
