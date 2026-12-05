"""Explainable rule-based pricing recommendations for surplus listings."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


CENT = Decimal("0.01")


class PricingInputError(ValueError):
    """Pricing inputs are malformed or violate listing inventory constraints."""


@dataclass(frozen=True)
class PricingPolicy:
    time_bands: tuple[tuple[float, float], ...] = ((240, 0), (120, 5), (60, 10), (30, 15), (0, 20))
    inventory_bands: tuple[tuple[int, float], ...] = ((20, 10), (10, 5), (0, 0))
    max_combined_discount_percent: Decimal = Decimal("30")
    price_floor_percent: Decimal = Decimal("30")
    forecast_adjustments_enabled: bool = False
    max_forecast_discount_percent: Decimal = Decimal("5")


DEFAULT_POLICY = PricingPolicy()


def _decimal(value: Any, name: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise PricingInputError(f"{name} must be a valid monetary amount") from None
    if not number.is_finite() or number < 0:
        raise PricingInputError(f"{name} must be finite and nonnegative")
    return number


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def validate_pricing_inputs(*, regular_price: Any, current_discounted_price: Any, available_quantity: int) -> None:
    regular = _decimal(regular_price, "regular_price")
    current = _decimal(current_discounted_price, "current_discounted_price")
    if current > regular:
        raise PricingInputError("current_discounted_price cannot exceed regular_price")
    if isinstance(available_quantity, bool) or not isinstance(available_quantity, int) or available_quantity < 0:
        raise PricingInputError("available_quantity must be a nonnegative integer")


def time_adjustment(minutes_remaining: float, policy: PricingPolicy = DEFAULT_POLICY) -> float:
    if minutes_remaining <= 0:
        return 0.0
    for index, (threshold, percentage) in enumerate(policy.time_bands):
        if index == 0:
            if minutes_remaining > threshold:
                return float(percentage)
            continue
        if minutes_remaining >= threshold:
            return float(percentage)
    return float(policy.time_bands[-1][1]) if policy.time_bands else 0.0


def inventory_adjustment(available_quantity: int, policy: PricingPolicy = DEFAULT_POLICY) -> float:
    if available_quantity < 0:
        raise PricingInputError("available_quantity must be nonnegative")
    for threshold, percentage in policy.inventory_bands:
        if available_quantity >= threshold:
            return float(percentage)
    return float(policy.inventory_bands[-1][1]) if policy.inventory_bands else 0.0


def recommend_price(*, regular_price: Any, current_discounted_price: Any, available_quantity: int,
                    minutes_remaining: float, forecast_adjustment_percent: float = 0.0,
                    forecast_context: dict[str, Any] | None = None,
                    policy: PricingPolicy = DEFAULT_POLICY) -> dict[str, Any]:
    """Compute a non-increasing discounted price using Decimal arithmetic.

    Forecast context is accepted only when the opt-in policy is enabled and
    the caller has passed a fully eligible, actual-data restaurant context.
    """
    validate_pricing_inputs(regular_price=regular_price, current_discounted_price=current_discounted_price,
                            available_quantity=available_quantity)
    regular = _decimal(regular_price, "regular_price")
    current = _decimal(current_discounted_price, "current_discounted_price")
    if available_quantity == 0:
        return {"available": False, "recommended_price": _money(current), "time_adjustment_percent": 0.0,
                "inventory_adjustment_percent": 0.0, "forecast_adjustment_percent": 0.0,
                "pricing_strategy": "rule_based", "reasons": ["Listing is sold out; no active recommendation is available."],
                "constraints": ["sold_out"]}
    try:
        minutes = float(minutes_remaining)
    except (TypeError, ValueError):
        raise PricingInputError("minutes_remaining must be a finite number") from None
    if not (minutes == minutes and abs(minutes) != float("inf")):
        raise PricingInputError("minutes_remaining must be a finite number")
    if minutes <= 0:
        return {"available": False, "recommended_price": _money(current), "time_adjustment_percent": 0.0,
                "inventory_adjustment_percent": 0.0, "forecast_adjustment_percent": 0.0,
                "pricing_strategy": "rule_based", "reasons": ["Pickup window has closed; no active recommendation is available."],
                "constraints": ["pickup_deadline_passed"]}

    time_pct = time_adjustment(minutes, policy)
    inventory_pct = inventory_adjustment(available_quantity, policy)
    forecast_pct = 0.0
    forecast_skip_reason = None
    if policy.forecast_adjustments_enabled:
        context = forecast_context or {}
        if context.get("eligible") and context.get("dataset_source") == "actual" and not context.get("demonstration_only", True):
            forecast_pct = min(float(policy.max_forecast_discount_percent), max(0.0, float(forecast_adjustment_percent)))
        else:
            forecast_skip_reason = context.get("reason", "Forecast context did not pass eligibility checks.")
    elif forecast_context is not None:
        forecast_skip_reason = "Forecast adjustments are disabled by policy pending actual-data validation."

    combined_pct = min(float(policy.max_combined_discount_percent), time_pct + inventory_pct + forecast_pct)
    floor = regular * policy.price_floor_percent / Decimal("100")
    proposed = _money(current * (Decimal("100") - Decimal(str(combined_pct))) / Decimal("100"))
    floor_rounded = _money(floor)
    constraints = ["price_not_above_regular_price", "price_not_above_current_discounted_price", "nonnegative_price"]
    reasons = []
    if current < floor:
        proposed = _money(current)
        constraints.append("existing_price_below_policy_floor_preserved")
        reasons.append("Current discounted price is already below the configured floor; it will not be raised.")
    else:
        proposed = max(floor_rounded, proposed)
        if proposed == floor_rounded and combined_pct > 0:
            constraints.append("policy_floor_applied")
        if time_pct:
            reasons.append(f"Pickup closes in {minutes:g} minutes; time rule adds {time_pct:g}%.")
        if inventory_pct:
            reasons.append(f"Available quantity is {available_quantity}; inventory rule adds {inventory_pct:g}%.")
        if forecast_pct:
            reasons.append(f"Eligible actual restaurant-level context adds {forecast_pct:g}% within the configured cap.")
    proposed = min(regular, current, max(Decimal("0"), proposed))
    if not reasons:
        reasons.append("No additional discount is indicated by the current rule thresholds.")
    if forecast_skip_reason:
        reasons.append(f"Forecast adjustment skipped: {forecast_skip_reason}")
    return {"available": True, "recommended_price": _money(proposed), "time_adjustment_percent": time_pct,
            "inventory_adjustment_percent": inventory_pct, "forecast_adjustment_percent": forecast_pct,
            "pricing_strategy": "hybrid" if forecast_pct else "rule_based", "reasons": reasons,
            "constraints": constraints, "floor_price": floor_rounded,
            "combined_additional_discount_percent": combined_pct}


def forecast_eligibility(*, metadata: dict[str, Any], forecast: dict[str, Any] | None,
                         restaurant_id: int, target_date, now, policy: PricingPolicy = DEFAULT_POLICY) -> dict[str, Any]:
    """Strict opt-in gate for bounded context; never permits synthetic data."""
    if not policy.forecast_adjustments_enabled:
        return {"eligible": False, "reason": "Forecast adjustments are disabled pending actual-data validation."}
    if not metadata or forecast is None:
        return {"eligible": False, "reason": "A required actual forecast or its metadata is unavailable."}
    try:
        trained = __import__("datetime").datetime.fromisoformat(metadata["training_timestamp"].replace("Z", "+00:00"))
        age_days = (now - trained).total_seconds() / 86400
        metrics = metadata["selected_metrics"]
        mae, r2 = float(metrics["mae"]), metrics.get("r2")
        sample_count = int(metadata["testing_sample_count"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return {"eligible": False, "reason": "Forecast metadata is incomplete or invalid."}
    if metadata.get("dataset_source") != "actual" or metadata.get("demonstration_only") is not False:
        return {"eligible": False, "reason": "Synthetic or non-actual model forecasts are never used for operational pricing."}
    if age_days < 0 or age_days > 30:
        return {"eligible": False, "reason": "Forecast model is stale or has a future training timestamp."}
    if sample_count < 60 or not mae >= 0 or r2 is None or float(r2) < 0.2:
        return {"eligible": False, "reason": "Forecast model does not meet minimum holdout quality policy (60 scored samples and R² at least 0.20)."}
    if forecast.get("restaurant_id") != restaurant_id or forecast.get("dataset_source") != "actual" or forecast.get("demonstration_only") is not False:
        return {"eligible": False, "reason": "Forecast source or restaurant scope does not match this listing."}
    days = forecast.get("forecasts") or []
    selected = next((item for item in days if str(item.get("date")) == str(target_date)), None)
    if selected is None or "predicted_booked_quantity" not in selected or "predicted_surplus_quantity" not in selected:
        return {"eligible": False, "reason": "Comparable demand and surplus forecasts are unavailable for the pickup date."}
    demand, surplus = float(selected["predicted_booked_quantity"]), float(selected["predicted_surplus_quantity"])
    if demand < 0 or surplus < 0:
        return {"eligible": False, "reason": "Forecast quantities are invalid."}
    if surplus <= demand * 1.25:
        return {"eligible": False, "reason": "Forecasted supply is not sufficiently above demand to justify a further discount."}
    return {"eligible": True, "dataset_source": "actual", "demonstration_only": False,
            "restaurant_id": restaurant_id, "target_date": str(target_date), "demand_quantity": demand,
            "surplus_quantity": surplus, "adjustment_percent": min(float(policy.max_forecast_discount_percent), 5.0),
            "reason": "Actual-data restaurant-level supply materially exceeds observed-booking demand context."}
