"""Read-only listing pricing recommendations and forecast policy gates."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.ml.dynamic_pricing import DEFAULT_POLICY, PricingPolicy, forecast_eligibility, recommend_price, validate_pricing_inputs
from app.ml.demand_forecasting import InsufficientDemandHistory
from app.ml.model_registry import ModelUnavailableError
from app.ml.surplus_prediction import InsufficientSurplusHistory
from app.models.listing import FoodListing
from app.services.demand_service import forecast_demand
from app.services.listings import validate_publishable_listing
from app.services.pickup_schedule import campus_now, pickup_window_datetimes
from app.services.surplus_service import forecast_surplus

LOCAL_TZ = ZoneInfo("Asia/Kolkata")
ACTIVE_STATUSES = {"published", "available"}


def _percent(amount: Decimal, regular: Decimal) -> float:
    if regular == 0:
        return 0.0
    return float(((regular - amount) / regular * Decimal("100")).quantize(Decimal("0.01")))


def _forecast_context(*, restaurant_id: int, target_date, db: Session, now: datetime,
                      policy: PricingPolicy) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Fetch actual-only forecast context when enabled and a pickup date is known."""
    if not policy.forecast_adjustments_enabled:
        return None, {"available": False, "source": None, "reason": "Forecast adjustments are disabled pending actual-data validation."}
    try:
        demand = forecast_demand(restaurant_id=restaurant_id, start_date=target_date, horizon=1, source="actual", db=db)
        surplus = forecast_surplus(restaurant_id=restaurant_id, start_date=target_date, horizon=1, source="actual", db=db)
        demand_day = next((item for item in demand.get("forecasts", []) if str(item.get("date")) == str(target_date)), None)
        surplus_day = next((item for item in surplus.get("forecasts", []) if str(item.get("date")) == str(target_date)), None)
        if demand_day is None or surplus_day is None:
            reason = "Demand and surplus forecasts are not both available for the confirmed pickup date."
            return {"eligible": False, "reason": reason}, {"available": False, "source": "actual", "reason": reason}
        if any(item.get("dataset_source") != "actual" or item.get("demonstration_only") is not False
               or item.get("restaurant_id") != restaurant_id for item in (demand, surplus)):
            reason = "Forecast source or restaurant scope does not match this listing."
            return {"eligible": False, "reason": reason}, {"available": False, "source": None, "reason": reason}
        combined = {"restaurant_id": restaurant_id, "dataset_source": demand.get("dataset_source"),
                    "demonstration_only": demand.get("demonstration_only"),
                    "forecasts": [{"date": target_date,
                                   "predicted_booked_quantity": demand_day.get("predicted_booked_quantity"),
                                   "predicted_surplus_quantity": surplus_day.get("predicted_surplus_quantity")}]}
        demand_gate = forecast_eligibility(metadata=demand.get("model", {}), forecast=combined, restaurant_id=restaurant_id,
                                           target_date=target_date, now=now, policy=policy)
        surplus_gate = forecast_eligibility(metadata=surplus.get("model", {}), forecast=combined, restaurant_id=restaurant_id,
                                            target_date=target_date, now=now, policy=policy)
        if not demand_gate.get("eligible") or not surplus_gate.get("eligible"):
            reason = demand_gate.get("reason") if not demand_gate.get("eligible") else surplus_gate.get("reason")
            return {"eligible": False, "reason": reason}, {"available": False, "source": "actual", "reason": reason}
        # Very small contextual adjustment only; restaurant totals are not
        # interpreted as listing or remaining-hour demand.
        adjustment = min(float(policy.max_forecast_discount_percent), 2.0)
        return {**demand_gate, "eligible": True, "adjustment_percent": adjustment}, {
            "available": True, "source": "actual", "reason": demand_gate.get("reason"),
            "demand_quantity": demand_gate["demand_quantity"], "surplus_quantity": demand_gate["surplus_quantity"]}
    except (ModelUnavailableError, InsufficientDemandHistory, InsufficientSurplusHistory, ValueError) as exc:
        return {"eligible": False, "reason": str(exc)}, {"available": False, "source": "actual", "reason": str(exc)}


def _unavailable(listing: FoodListing, reason: str, *, now: datetime, forecast_info: dict[str, Any] | None = None) -> dict[str, Any]:
    regular = Decimal(str(listing.regular_price or 0)).quantize(Decimal("0.01"))
    current = Decimal(str(listing.discounted_price or 0)).quantize(Decimal("0.01"))
    return {"listing_id": listing.id, "restaurant_id": listing.restaurant_id, "available": False,
            "unavailable_reason": reason, "regular_price": regular, "current_discounted_price": current,
            "pickup_date": listing.pickup_date,
            "recommended_discounted_price": current, "current_discount_percentage": _percent(current, regular),
            "recommended_discount_percentage": _percent(current, regular), "additional_savings": Decimal("0.00"),
            "available_quantity": listing.available_quantity, "minutes_until_pickup_closes": None,
            "time_based_adjustment_percent": 0.0, "inventory_based_adjustment_percent": 0.0,
            "forecast_based_adjustment_percent": 0.0, "pricing_strategy": "rule_based",
            "applied_constraints": ["no_price_increase", "read_only_advisory"],
            "forecast_availability": forecast_info or {"available": False, "source": None, "reason": "Pickup date is not established."},
            "reasons": [reason], "recommendation_timestamp": now.isoformat(), "advisory_only": True}


def recommend_for_confirmed_pickup(*, listing: FoodListing, minutes_remaining: float, pickup_date: date,
                                  db: Session, now: datetime | None = None,
                                  policy: PricingPolicy = DEFAULT_POLICY) -> dict[str, Any]:
    """Price after a trusted upstream source has established pickup date/time."""
    now = campus_now(now)
    validate_pricing_inputs(regular_price=listing.regular_price, current_discounted_price=listing.discounted_price,
                            available_quantity=listing.available_quantity)
    if listing.status not in ACTIVE_STATUSES:
        return _unavailable(listing, f"Listing status '{listing.status}' is not eligible for pricing recommendations.", now=now.astimezone(LOCAL_TZ))
    if listing.available_quantity == 0:
        return _unavailable(listing, "Listing is sold out; no active recommendation is available.", now=now.astimezone(LOCAL_TZ))
    try:
        validate_publishable_listing(listing)
    except Exception as exc:
        detail = getattr(exc, "detail", str(exc))
        return _unavailable(listing, f"Listing eligibility checks failed: {detail}", now=now.astimezone(LOCAL_TZ))
    forecast_context, forecast_info = _forecast_context(restaurant_id=listing.restaurant_id,
        target_date=pickup_date, db=db, now=now.astimezone(LOCAL_TZ), policy=policy)
    forecast_pct = float((forecast_context or {}).get("adjustment_percent", 0.0))
    result = recommend_price(regular_price=listing.regular_price,
        current_discounted_price=listing.discounted_price, available_quantity=listing.available_quantity,
        minutes_remaining=minutes_remaining, forecast_adjustment_percent=forecast_pct,
        forecast_context=forecast_context, policy=policy)
    regular = Decimal(str(listing.regular_price)).quantize(Decimal("0.01"))
    current = Decimal(str(listing.discounted_price)).quantize(Decimal("0.01"))
    recommended = result["recommended_price"]
    unavailable_reason = None if result["available"] else "; ".join(result["reasons"])
    return {"listing_id": listing.id, "restaurant_id": listing.restaurant_id,
        "available": result["available"], "unavailable_reason": unavailable_reason,
        "pickup_date": pickup_date,
        "regular_price": regular, "current_discounted_price": current,
        "recommended_discounted_price": recommended,
        "current_discount_percentage": _percent(current, regular),
        "recommended_discount_percentage": _percent(recommended, regular),
        "additional_savings": max(Decimal("0.00"), current - recommended),
        "available_quantity": listing.available_quantity, "minutes_until_pickup_closes": float(minutes_remaining),
        "time_based_adjustment_percent": result["time_adjustment_percent"],
        "inventory_based_adjustment_percent": result["inventory_adjustment_percent"],
        "forecast_based_adjustment_percent": result["forecast_adjustment_percent"],
        "pricing_strategy": result["pricing_strategy"], "applied_constraints": result["constraints"],
        "forecast_availability": forecast_info, "reasons": result["reasons"],
        "recommendation_timestamp": now.astimezone(LOCAL_TZ).isoformat(), "advisory_only": True}


def get_pricing_recommendation(*, listing: FoodListing, db: Session, now: datetime | None = None,
                               policy: PricingPolicy = DEFAULT_POLICY) -> dict[str, Any]:
    """Return an explainable recommendation without mutating persistent state."""
    now = now or datetime.now(LOCAL_TZ)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now_local = now.astimezone(LOCAL_TZ)
    validate_pricing_inputs(regular_price=listing.regular_price, current_discounted_price=listing.discounted_price,
                            available_quantity=listing.available_quantity)
    if listing.status not in ACTIVE_STATUSES:
        return _unavailable(listing, f"Listing status '{listing.status}' is not eligible for pricing recommendations.", now=now_local)
    if listing.available_quantity == 0:
        return _unavailable(listing, "Listing is sold out; no active recommendation is available.", now=now_local)
    if listing.pickup_date is None:
        return _unavailable(listing, "Pickup date is missing; legacy listings remain unchanged until explicitly updated.",
                            now=now_local, forecast_info={"available": False, "source": None,
                            "reason": "Forecasts skipped because the pickup date is missing."})
    try:
        validate_publishable_listing(listing)
    except Exception as exc:
        detail = getattr(exc, "detail", str(exc))
        return _unavailable(listing, f"Listing eligibility checks failed: {detail}", now=now_local)

    try:
        window = pickup_window_datetimes(listing.pickup_date, listing.pickup_start_time, listing.pickup_end_time)
    except ValueError as exc:
        return _unavailable(listing, str(exc), now=now_local)
    _, deadline = window
    if deadline <= now_local:
        return _unavailable(listing, "Pickup window has expired; no active pricing recommendation is available.", now=now_local)
    minutes_remaining = (deadline - now_local).total_seconds() / 60
    return recommend_for_confirmed_pickup(listing=listing, minutes_remaining=minutes_remaining,
        pickup_date=listing.pickup_date, db=db, now=now_local, policy=policy)
