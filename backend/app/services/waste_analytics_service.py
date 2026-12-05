"""Read-only food rescue and inventory analytics over operational records."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session, aliased

from app.models.booking import Booking
from app.models.inventory_movement import InventoryMovement
from app.models.listing import FoodListing
from app.models.restaurant import RestaurantProfile
from app.services.analytics_dates import analytics_date_range, local_period, validate_grouping
from app.services.pickup_schedule import LOCAL_TZ, campus_now, pickup_deadline_expired

RESERVED = ("pending", "confirmed", "ready_for_pickup")
ALL_STATUSES = ("pending", "confirmed", "ready_for_pickup", "completed", "cancelled", "no_show")
ZERO = Decimal("0.00")


def _int(value: Any) -> int:
    return int(value or 0)


def _money(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _range(start_date: date | None, end_date: date | None, now: datetime | None):
    return analytics_date_range(start_date, end_date, now=now)


def _cohort_listings(db: Session, start: date, end: date, restaurant_id: int | None):
    query = db.query(FoodListing).filter(
        FoodListing.pickup_date >= start, FoodListing.pickup_date <= end,
    )
    if restaurant_id is not None:
        query = query.filter(FoodListing.restaurant_id == restaurant_id)
    return query.order_by(FoodListing.id.asc()).all()


def _movement_evidence(db: Session, listing_ids: list[int]):
    if not listing_ids:
        return {}, {}, {}, set()
    rows = db.query(InventoryMovement).filter(
        InventoryMovement.listing_id.in_(listing_ids),
    ).order_by(InventoryMovement.listing_id, InventoryMovement.id).all()
    initial: dict[int, int] = {}
    initial_counts: dict[int, int] = defaultdict(int)
    sums: dict[int, int] = defaultdict(int)
    manual: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for movement in rows:
        lid = movement.listing_id
        sums[lid] += movement.quantity_change
        if movement.movement_type == "initial_stock":
            initial_counts[lid] += 1
            if lid not in initial:
                initial[lid] = movement.new_quantity
        elif movement.movement_type == "manual_adjustment":
            if movement.quantity_change > 0:
                manual[lid][0] += movement.quantity_change
            elif movement.quantity_change < 0:
                manual[lid][1] += abs(movement.quantity_change)
    inconsistent = {
        listing.id for listing in db.query(FoodListing).filter(FoodListing.id.in_(listing_ids)).all()
        if sums.get(listing.id, 0) != listing.available_quantity
    }
    return initial, dict(initial_counts), dict(manual), inconsistent


def _booking_evidence(db: Session, listing_ids: list[int]):
    if not listing_ids:
        return {}
    rows = db.query(
        Booking.listing_id, Booking.status, func.count(Booking.id),
        func.coalesce(func.sum(Booking.quantity), 0),
    ).filter(Booking.listing_id.in_(listing_ids)).group_by(
        Booking.listing_id, Booking.status,
    ).all()
    by_listing: dict[int, dict[str, dict[str, int]]] = defaultdict(dict)
    for listing_id, status, count, quantity in rows:
        by_listing[listing_id][status] = {"count": _int(count), "quantity": _int(quantity)}
    return by_listing


def _status_totals(bookings_by_listing: dict[int, dict[str, dict[str, int]]]):
    result = {status: {"count": 0, "quantity": 0} for status in ALL_STATUSES}
    for statuses in bookings_by_listing.values():
        for status, totals in statuses.items():
            if status not in result:
                result[status] = {"count": 0, "quantity": 0}
            result[status]["count"] += totals["count"]
            result[status]["quantity"] += totals["quantity"]
    return result


def _rescue_metrics(listings, initial: dict[int, int], initial_counts: dict[int, int],
                    manual: dict[int, list[int]], inconsistent: set[int], bookings_by_listing):
    ids = [listing.id for listing in listings]
    positive = sum(value[0] for value in manual.values())
    negative = sum(value[1] for value in manual.values())
    initial_units = sum(initial.values())
    documented_net = initial_units + positive - negative
    statuses = _status_totals(bookings_by_listing)
    collected = statuses.get("completed", {}).get("quantity", 0)
    missing_initial = sum(1 for lid in ids if initial_counts.get(lid, 0) == 0)
    duplicate_initial = sum(1 for lid in ids if initial_counts.get(lid, 0) > 1)
    incomplete = missing_initial > 0 or duplicate_initial > 0 or bool(inconsistent)
    rate = None if incomplete or documented_net <= 0 else round(collected / documented_net, 6)
    rate_status = ("unavailable_incomplete_supply" if incomplete else
                   "unavailable_zero_or_negative_supply" if documented_net <= 0 else
                   "inconsistent_collected_exceeds_supply" if collected > documented_net else "calculated")
    return {
        "listing_count": len(listings),
        "current_remaining_stock_units": sum(listing.available_quantity for listing in listings),
        "initial_stock_units": initial_units,
        "additional_supply_units": positive,
        "negative_manual_adjustment_units": negative,
        "net_adjusted_supply_units": documented_net,
        "documented_supply_units": None if incomplete or documented_net < 0 else documented_net,
        "booked_quantity_units": sum(t["quantity"] for s in bookings_by_listing.values() for t in s.values()),
        "collected_quantity_units": collected,
        "food_rescue_rate": rate,
        "food_rescue_rate_status": rate_status,
        "supply_reconciliation_problem_count": len(inconsistent),
        "rescue_rate_reconciliation_problem": bool(documented_net > 0 and collected > documented_net),
    }


def _potential_waste(listings, bookings_by_listing, now: datetime):
    available = reserved = no_show = expired_count = future_count = 0
    for listing in listings:
        if listing.pickup_date is None:
            continue
        status_quantities = bookings_by_listing.get(listing.id, {})
        if pickup_deadline_expired(listing.pickup_date, listing.pickup_end_time, now):
            expired_count += 1
            available += listing.available_quantity
            reserved += sum(status_quantities.get(status, {}).get("quantity", 0) for status in RESERVED)
            no_show += status_quantities.get("no_show", {}).get("quantity", 0)
        else:
            future_count += 1
    return {
        "expired_listing_count": expired_count,
        "future_or_active_listing_count": future_count,
        "uncollected_available_stock_units": available,
        "unresolved_expired_reservation_units": reserved,
        "expired_no_show_booking_units": no_show,
        "combined_potential_waste_units": None,
        "combined_potential_waste_status": "not_calculated_separate_indicators_only",
        "confirmed_disposal_units": None,
        "interpretation": "Expired available stock and unresolved reservations are separate indicators. No-show quantities are separately reported; none proves physical disposal.",
    }


def _booking_cohort_totals(db: Session, start_at: datetime, end_at: datetime, restaurant_id: int | None):
    query = db.query(
        Booking.status, func.count(Booking.id), func.coalesce(func.sum(Booking.quantity), 0),
        func.coalesce(func.sum(Booking.total_amount), 0),
        func.coalesce(func.sum(Booking.unit_price * Booking.quantity), 0),
    ).join(FoodListing, Booking.listing_id == FoodListing.id).filter(
        Booking.booking_date >= start_at, Booking.booking_date < end_at,
    )
    if restaurant_id is not None:
        query = query.filter(FoodListing.restaurant_id == restaurant_id)
    rows = query.group_by(Booking.status).all()
    totals = {status: {"count": 0, "quantity": 0, "value": ZERO, "unit_price_value": ZERO} for status in ALL_STATUSES}
    for status, count, quantity, amount, unit_value in rows:
        totals.setdefault(status, {"count": 0, "quantity": 0, "value": ZERO, "unit_price_value": ZERO})
        totals[status] = {"count": _int(count), "quantity": _int(quantity), "value": _money(amount), "unit_price_value": _money(unit_value)}
    return totals


def _financial_metrics(totals):
    completed = totals.get("completed", {})
    count = completed.get("count", 0)
    quantity = completed.get("quantity", 0)
    amount = completed.get("value", ZERO)
    unit_value = completed.get("unit_price_value", ZERO)
    return {
        "completed_booking_value": amount,
        "student_expenditure_on_completed_bookings": amount,
        "average_completed_booking_value": (amount / count).quantize(Decimal("0.01")) if count else None,
        "average_paid_unit_price": (unit_value / quantity).quantize(Decimal("0.01")) if quantity else None,
        "verified_historical_student_savings": None,
        "verified_savings_status": "unavailable_no_regular_price_snapshot",
        "currency_assumption": "Amounts use the application's shared currency convention; no currency code or payment settlement record is stored.",
        "value_is_settled_revenue": False,
    }


def _trend_rows(db: Session, start_at: datetime, end_at: datetime, group_by: str,
                restaurant_id: int | None, now: datetime | None = None):
    local_now = campus_now(now)
    initial_alias = aliased(InventoryMovement)
    first_initial_id = db.query(func.min(initial_alias.id)).filter(
        initial_alias.listing_id == InventoryMovement.listing_id,
        initial_alias.movement_type == "initial_stock",
    ).correlate(InventoryMovement).scalar_subquery()
    movement_query = db.query(InventoryMovement.listing_id, InventoryMovement.created_at, InventoryMovement.movement_type, InventoryMovement.quantity_change).filter(
        InventoryMovement.created_at >= start_at, InventoryMovement.created_at < end_at,
        or_(InventoryMovement.movement_type != "initial_stock", InventoryMovement.id == first_initial_id),
    ).order_by(InventoryMovement.id.asc())
    booking_query = db.query(Booking.booking_date, Booking.status, Booking.quantity, Booking.total_amount).join(
        FoodListing, Booking.listing_id == FoodListing.id,
    ).filter(Booking.booking_date >= start_at, Booking.booking_date < end_at)
    if restaurant_id is not None:
        movement_query = movement_query.join(FoodListing, InventoryMovement.listing_id == FoodListing.id).filter(FoodListing.restaurant_id == restaurant_id)
        booking_query = booking_query.filter(FoodListing.restaurant_id == restaurant_id)
    result: dict[date, dict[str, Any]] = defaultdict(lambda: {
        "supplied_quantity_units": 0, "positive_manual_adjustment_units": 0,
        "negative_manual_adjustment_units": 0, "booked_quantity_units": 0,
        "collected_quantity_units_current_status": 0, "cancelled_quantity_units_current_status": 0,
        "no_show_quantity_units_current_status": 0, "completed_booking_value_current_status": ZERO,
        "booking_count": 0,
    })
    for listing_id, timestamp, movement_type, quantity in movement_query.all():
        period = local_period(timestamp, group_by)
        row = result[period]
        if movement_type == "initial_stock":
            row["supplied_quantity_units"] += max(0, quantity)
        elif movement_type == "manual_adjustment":
            if quantity > 0:
                row["supplied_quantity_units"] += quantity
                row["positive_manual_adjustment_units"] += quantity
            elif quantity < 0:
                row["negative_manual_adjustment_units"] += abs(quantity)
    for timestamp, status, quantity, amount in booking_query.all():
        row = result[local_period(timestamp, group_by)]
        row["booking_count"] += 1
        row["booked_quantity_units"] += quantity
        if status == "completed":
            row["collected_quantity_units_current_status"] += quantity
            row["completed_booking_value_current_status"] += _money(amount)
        elif status == "cancelled":
            row["cancelled_quantity_units_current_status"] += quantity
        elif status == "no_show":
            row["no_show_quantity_units_current_status"] += quantity
    # Rescue trend values are grouped by the same pickup-date listing cohort for both
    # the documented supply denominator and currently completed booking numerator.
    cohort_start = start_at.astimezone(LOCAL_TZ).date()
    cohort_end = (end_at.astimezone(LOCAL_TZ) - timedelta(days=1)).date()
    cohort_listings = _cohort_listings(db, cohort_start, cohort_end, restaurant_id)
    cohort_ids = [listing.id for listing in cohort_listings]
    initial, initial_counts, manual, inconsistent = _movement_evidence(db, cohort_ids)
    cohort_bookings = _booking_evidence(db, cohort_ids)
    cohort_rows: dict[date, dict[str, Any]] = defaultdict(lambda: {
        "pickup_cohort_listing_count": 0,
        "pickup_cohort_documented_supply_units": 0,
        "pickup_cohort_collected_quantity_units_current_status": 0,
        "pickup_cohort_food_rescue_rate": None,
        "pickup_cohort_supply_data_complete": True,
        "pickup_cohort_expired_listing_count": 0,
        "pickup_cohort_open_listing_count": 0,
        "_supply": 0,
        "_collected": 0,
    })
    for listing in cohort_listings:
        period = local_period(datetime.combine(listing.pickup_date, time.min, LOCAL_TZ), group_by)
        row = cohort_rows[period]
        row["pickup_cohort_listing_count"] += 1
        if initial_counts.get(listing.id) == 1 and listing.id not in inconsistent:
            supply = initial.get(listing.id, 0) + manual.get(listing.id, [0, 0])[0] - manual.get(listing.id, [0, 0])[1]
            row["pickup_cohort_documented_supply_units"] += supply
            row["_supply"] += supply
        else:
            row["pickup_cohort_supply_data_complete"] = False
        collected = cohort_bookings.get(listing.id, {}).get("completed", {}).get("quantity", 0)
        row["pickup_cohort_collected_quantity_units_current_status"] += collected
        row["_collected"] += collected
        if pickup_deadline_expired(listing.pickup_date, listing.pickup_end_time, local_now):
            row["pickup_cohort_expired_listing_count"] += 1
        else:
            row["pickup_cohort_open_listing_count"] += 1
    for row in cohort_rows.values():
        if row["pickup_cohort_supply_data_complete"] and row["_supply"] > 0:
            row["pickup_cohort_food_rescue_rate"] = round(row["_collected"] / row["_supply"], 6)
        row["pickup_cohort_rescue_rate_reconciliation_problem"] = bool(
            row["_supply"] > 0 and row["_collected"] > row["_supply"]
        )
        row["pickup_cohort_state"] = (
            "mixed" if row["pickup_cohort_expired_listing_count"] and row["pickup_cohort_open_listing_count"]
            else "expired_or_finalized" if row["pickup_cohort_expired_listing_count"]
            else "open"
        )
        row.pop("_supply")
        row.pop("_collected")
    periods = sorted(set(result) | set(cohort_rows))
    return [{"period_start": period, **result.get(period, {}), **cohort_rows.get(period, {})}
            for period in periods]


def _metrics_for_scope(db: Session, *, start: date, end: date, start_at: datetime,
                       end_at: datetime, restaurant_id: int | None, now: datetime):
    listings = _cohort_listings(db, start, end, restaurant_id)
    ids = [listing.id for listing in listings]
    initial, initial_counts, manual, inconsistent = _movement_evidence(db, ids)
    bookings_by_listing = _booking_evidence(db, ids)
    rescue = _rescue_metrics(listings, initial, initial_counts, manual, inconsistent, bookings_by_listing)
    status_totals = _booking_cohort_totals(db, start_at, end_at, restaurant_id)
    total_count = sum(row["count"] for row in status_totals.values())
    total_quantity = sum(row["quantity"] for row in status_totals.values())
    status_breakdown = {key: {"booking_count": value["count"], "quantity_units": value["quantity"]}
                        for key, value in status_totals.items()}
    created_query = db.query(func.count(FoodListing.id)).filter(
        FoodListing.created_at >= start_at, FoodListing.created_at < end_at,
    )
    if restaurant_id is not None:
        created_query = created_query.filter(FoodListing.restaurant_id == restaurant_id)
    created_listing_count = _int(created_query.scalar())
    undated_query = db.query(func.count(FoodListing.id)).filter(
        FoodListing.pickup_date.is_(None), FoodListing.created_at >= start_at, FoodListing.created_at < end_at,
    )
    if restaurant_id is not None:
        undated_query = undated_query.filter(FoodListing.restaurant_id == restaurant_id)
    missing_pickup = _int(undated_query.scalar())
    rescue.update({
        "total_food_listings": rescue["listing_count"],
        "total_documented_food_supply_units": rescue["documented_supply_units"],
        "total_collected_units": rescue["collected_quantity_units"],
        "booking_status_breakdown": status_breakdown,
        "total_booking_count": total_count,
        "total_booked_quantity_units": total_quantity,
        "active_reserved_quantity_units": sum(status_totals.get(status, {}).get("quantity", 0) for status in RESERVED),
        "completed_booking_count": status_totals.get("completed", {}).get("count", 0),
        "collected_quantity_in_booking_date_range_units": status_totals.get("completed", {}).get("quantity", 0),
        "cancelled_booking_count": status_totals.get("cancelled", {}).get("count", 0),
        "cancelled_booking_quantity_units": status_totals.get("cancelled", {}).get("quantity", 0),
        "no_show_booking_count": status_totals.get("no_show", {}).get("count", 0),
        "no_show_booking_quantity_units": status_totals.get("no_show", {}).get("quantity", 0),
        "booking_count_in_booking_date_range": total_count,
        "booked_quantity_in_booking_date_range_units": total_quantity,
    })
    rescue.update(_potential_waste(listings, bookings_by_listing, now))
    rescue.update(_financial_metrics(status_totals))
    return rescue, status_breakdown, created_listing_count, missing_pickup, listings, bookings_by_listing, initial, initial_counts, manual, inconsistent


def _data_quality(start, end, listings, initial_counts, inconsistent, missing_pickup,
                  *, now, status_breakdown):
    listing_ids = {listing.id for listing in listings}
    missing_initial = sum(1 for lid in listing_ids if initial_counts.get(lid, 0) == 0)
    duplicate_initial = sum(1 for lid in listing_ids if initial_counts.get(lid, 0) > 1)
    return {
        "source": "operational PostgreSQL-compatible SQLAlchemy database records",
        "generated_at": now,
        "selected_date_range": {"start_date": start, "end_date": end},
        "timezone": "Asia/Kolkata",
        "listing_cohort_definition": "Food listings whose pickup_date is within the selected inclusive local-calendar range.",
        "booking_date_definition": "Booking cohorts use booking_date; current status is applied at query time because status transition timestamps are not stored.",
        "completion_timestamp_available": False,
        "listing_creation_date_used_for": "Listing creation counts and undated-listing coverage only.",
        "inventory_movement_date_used_for": "Movement trend cohorts only; supply denominators use movements for pickup-date listing cohorts across their available history.",
        "missing_pickup_date_listing_count_created_in_range": missing_pickup,
        "missing_initial_stock_movement_listing_count": missing_initial,
        "duplicate_initial_stock_movement_listing_count": duplicate_initial,
        "inconsistent_inventory_listing_count": len(inconsistent),
        "historical_regular_price_snapshot_available": False,
        "historical_completion_timestamps_available": False,
        "status_counts_are_historical_snapshots": False,
        "status_breakdown_current_status_by_booking_date": status_breakdown,
        "synthetic_data_used": False,
        "environmental_impact_metrics_available": False,
        "supply_totals_complete": not (missing_initial or duplicate_initial or inconsistent),
        "records": {
            "pickup_date_listing_cohort": len(listings),
            "bookings_in_booking_date_range": sum(value["booking_count"] for value in status_breakdown.values()),
        },
    }


def get_restaurant_waste_analytics(db: Session, restaurant_id: int, *, start_date: date | None = None,
        end_date: date | None = None, group_by: str | None = None, now: datetime | None = None):
    start, end, start_at, end_at = _range(start_date, end_date, now)
    if group_by is not None:
        validate_grouping(group_by)
    local_now = campus_now(now)
    restaurant = db.query(RestaurantProfile).filter(RestaurantProfile.id == restaurant_id).first()
    if restaurant is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Restaurant not found")
    metrics, status_breakdown, created, missing_pickup, listings, booking_evidence, initial, initial_counts, manual, inconsistent = _metrics_for_scope(
        db, start=start, end=end, start_at=start_at, end_at=end_at, restaurant_id=restaurant_id, now=local_now,
    )
    quality = _data_quality(start, end, listings, initial_counts, inconsistent, missing_pickup,
                            now=local_now, status_breakdown=status_breakdown)
    quality["listing_creation_count_in_range"] = created
    quality["records"]["inventory_movements_for_pickup_cohort"] = _int(db.query(func.count(InventoryMovement.id)).filter(
        InventoryMovement.listing_id.in_([listing.id for listing in listings])).scalar()) if listings else 0
    trends = _trend_rows(db, start_at, end_at, group_by, restaurant_id, local_now) if group_by else []
    return {"scope": "restaurant", "restaurant_id": restaurant.id, "restaurant_name": restaurant.restaurant_name,
            "generated_at": local_now, "period": {"start_date": start, "end_date": end, "group_by": group_by},
            "metrics": metrics, "data_quality": quality, "trends": trends}


def get_platform_waste_analytics(db: Session, *, start_date: date | None = None,
        end_date: date | None = None, group_by: str | None = None, limit: int = 50,
        offset: int = 0, now: datetime | None = None):
    start, end, start_at, end_at = _range(start_date, end_date, now)
    if group_by is not None:
        validate_grouping(group_by)
    if limit < 1 or limit > 100 or offset < 0 or offset > 10000:
        raise ValueError("limit must be 1-100 and offset must be 0-10000")
    local_now = campus_now(now)
    metrics, status_breakdown, created, missing_pickup, listings, booking_evidence, initial, initial_counts, manual, inconsistent = _metrics_for_scope(
        db, start=start, end=end, start_at=start_at, end_at=end_at, restaurant_id=None, now=local_now,
    )
    restaurants = db.query(RestaurantProfile).order_by(RestaurantProfile.restaurant_name, RestaurantProfile.id).all()
    per_restaurant = defaultdict(lambda: {"restaurant_id": None, "restaurant_name": None, "listing_count": 0,
        "documented_supply_units_partial": 0, "reserved_quantity_units": 0, "collected_quantity_units": 0,
        "uncollected_available_stock_units": 0, "expired_unresolved_reservation_units": 0,
        "expired_no_show_booking_units": 0, "completed_booking_value": ZERO,
        "food_rescue_rate": None, "supply_data_complete": True, "_net_supply_units": 0,
        "current_approval_status": None})
    for restaurant in restaurants:
        row = per_restaurant[restaurant.id]
        row.update(restaurant_id=restaurant.id, restaurant_name=restaurant.restaurant_name,
                   current_approval_status=restaurant.approval_status)
    for listing in listings:
        row = per_restaurant[listing.restaurant_id]
        row["listing_count"] += 1
        if initial_counts.get(listing.id) == 1 and listing.id not in inconsistent:
            supply = initial.get(listing.id, 0) + manual.get(listing.id, [0, 0])[0] - manual.get(listing.id, [0, 0])[1]
            row["documented_supply_units_partial"] += supply
            row["_net_supply_units"] += supply
        else:
            row["supply_data_complete"] = False
        row["collected_quantity_units"] += booking_evidence.get(listing.id, {}).get("completed", {}).get("quantity", 0)
        statuses = booking_evidence.get(listing.id, {})
        row["reserved_quantity_units"] += sum(statuses.get(status, {}).get("quantity", 0) for status in RESERVED)
        if pickup_deadline_expired(listing.pickup_date, listing.pickup_end_time, local_now):
            row["uncollected_available_stock_units"] += listing.available_quantity
            row["expired_unresolved_reservation_units"] += sum(statuses.get(status, {}).get("quantity", 0) for status in RESERVED)
            row["expired_no_show_booking_units"] += statuses.get("no_show", {}).get("quantity", 0)
    # Aggregate safely without joining bookings to movement records.
    revenue_rows = db.query(FoodListing.restaurant_id, func.coalesce(func.sum(Booking.total_amount), 0)).join(
        Booking, Booking.listing_id == FoodListing.id,
    ).filter(Booking.booking_date >= start_at, Booking.booking_date < end_at, Booking.status == "completed").group_by(FoodListing.restaurant_id).all()
    for rid, amount in revenue_rows:
        per_restaurant[rid]["completed_booking_value"] = _money(amount)
    for row in per_restaurant.values():
        collected = row["collected_quantity_units"]
        supply = row["_net_supply_units"]
        if row["supply_data_complete"] and supply > 0:
            row["food_rescue_rate"] = round(collected / supply, 6)
        if supply > 0 and collected > supply:
            row["rescue_rate_reconciliation_problem"] = True
        else:
            row["rescue_rate_reconciliation_problem"] = False
        row.pop("_net_supply_units")
    ordered = [per_restaurant[r.id] for r in restaurants]
    category_rows = defaultdict(lambda: {"category": None, "listing_count": 0, "documented_supply_units_partial": 0,
                                         "collected_quantity_units": 0, "food_rescue_rate": None,
                                         "supply_data_complete": True, "_net_supply_units": 0})
    for listing in listings:
        row = category_rows[listing.category]
        row.update(category=listing.category)
        row["listing_count"] += 1
        if initial_counts.get(listing.id) == 1 and listing.id not in inconsistent:
            supply = initial.get(listing.id, 0) + manual.get(listing.id, [0, 0])[0] - manual.get(listing.id, [0, 0])[1]
            row["documented_supply_units_partial"] += supply
            row["_net_supply_units"] += supply
        else:
            row["supply_data_complete"] = False
        row["collected_quantity_units"] += booking_evidence.get(listing.id, {}).get("completed", {}).get("quantity", 0)
    for row in category_rows.values():
        if row["supply_data_complete"] and row["_net_supply_units"] > 0:
            row["food_rescue_rate"] = round(row["collected_quantity_units"] / row["_net_supply_units"], 6)
        row["rescue_rate_reconciliation_problem"] = bool(
            row["_net_supply_units"] > 0 and row["collected_quantity_units"] > row["_net_supply_units"]
        )
        row.pop("_net_supply_units")
    quality = _data_quality(start, end, listings, initial_counts, inconsistent, missing_pickup,
                            now=local_now, status_breakdown=status_breakdown)
    quality.update({"listing_creation_count_in_range": created,
        "restaurant_eligibility_policy": "All currently recorded restaurant profiles are included, including currently suspended or unapproved profiles, to preserve historical activity.",
        "participating_restaurant_count": len(restaurants),
        "restaurants_with_completed_rescue_activity": sum(1 for row in ordered if row["collected_quantity_units"] > 0),
        "restaurant_breakdown_total": len(ordered), "category_breakdown_total": len(category_rows),
        "breakdown_limit": limit, "breakdown_offset": offset})
    quality["records"]["inventory_movements_for_pickup_cohort"] = _int(db.query(func.count(InventoryMovement.id)).filter(
        InventoryMovement.listing_id.in_([listing.id for listing in listings])).scalar()) if listings else 0
    metrics["total_participating_restaurants"] = len(restaurants)
    metrics["restaurants_with_food_rescue_activity"] = quality["restaurants_with_completed_rescue_activity"]
    metrics["restaurant_breakdown"] = ordered[offset:offset + limit]
    metrics["category_breakdown"] = sorted(category_rows.values(), key=lambda row: row["category"] or "")[offset:offset + limit]
    trends = _trend_rows(db, start_at, end_at, group_by, None, local_now) if group_by else []
    return {"scope": "platform", "restaurant_id": None, "restaurant_name": None,
        "generated_at": local_now, "period": {"start_date": start, "end_date": end, "group_by": group_by},
        "metrics": metrics, "data_quality": quality,
        "trends": trends, "restaurant_breakdown": ordered[offset:offset + limit],
        "category_breakdown": sorted(category_rows.values(), key=lambda row: row["category"] or "")[offset:offset + limit]}


def get_waste_trends(db: Session, *, start_date: date | None = None, end_date: date | None = None,
        group_by: str = "daily", restaurant_id: int | None = None, now: datetime | None = None):
    start, end, start_at, end_at = _range(start_date, end_date, now)
    validate_grouping(group_by)
    local_now = campus_now(now)
    trends = _trend_rows(db, start_at, end_at, group_by, restaurant_id, local_now)
    listings = _cohort_listings(db, start, end, restaurant_id)
    ids = [listing.id for listing in listings]
    _, initial_counts, _, inconsistent = _movement_evidence(db, ids)
    booking_status = _status_totals(_booking_evidence(db, ids))
    status_breakdown = {key: {"booking_count": value["count"], "quantity_units": value["quantity"]}
                        for key, value in booking_status.items()}
    undated_query = db.query(func.count(FoodListing.id)).filter(
        FoodListing.pickup_date.is_(None), FoodListing.created_at >= start_at, FoodListing.created_at < end_at,
    )
    created_query = db.query(func.count(FoodListing.id)).filter(
        FoodListing.created_at >= start_at, FoodListing.created_at < end_at,
    )
    if restaurant_id is not None:
        undated_query = undated_query.filter(FoodListing.restaurant_id == restaurant_id)
        created_query = created_query.filter(FoodListing.restaurant_id == restaurant_id)
    quality = _data_quality(start, end, listings, initial_counts, inconsistent,
        _int(undated_query.scalar()), now=local_now, status_breakdown=status_breakdown)
    quality["listing_creation_count_in_range"] = _int(created_query.scalar())
    quality["records"]["inventory_movements_for_pickup_cohort"] = _int(db.query(func.count(InventoryMovement.id)).filter(
        InventoryMovement.listing_id.in_(ids)).scalar()) if ids else 0
    return {"period": {"start_date": start, "end_date": end, "group_by": group_by},
            "timezone": "Asia/Kolkata", "restaurant_id": restaurant_id,
            "cohort_note": "Movement date series show recorded supply movements; booking date series are grouped by creation date and current status. No missing periods are filled with zero because historical coverage is not established.",
            "generated_at": local_now, "data_quality": quality, "trends": trends}
