"""Pure, explainable evidence scoring for event-to-restaurant matches."""
from __future__ import annotations

from datetime import timezone
from decimal import Decimal, InvalidOperation
from math import isfinite
import re
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DEFAULT_WEIGHTS = {
    "food_compatibility": 0.30,
    "budget_compatibility": 0.25,
    "capacity_evidence": 0.20,
    "campus_location_compatibility": 0.15,
    "historical_performance": 0.10,
}
MIN_PERFORMANCE_ORDERS = 3
PERFORMANCE_ORDER_SATURATION = 5


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))


def extract_event_requirements(event: Any) -> dict[str, Any]:
    attendees = getattr(event, "expected_attendees", None)
    budget_value = getattr(event, "budget", None)
    try:
        budget = Decimal(str(budget_value)) if budget_value is not None else None
        if budget is not None and (not budget.is_finite() or budget < 0):
            budget = None
    except (InvalidOperation, TypeError, ValueError):
        budget = None
    valid_attendees = isinstance(attendees, int) and not isinstance(attendees, bool) and attendees > 0
    requirement_text = " ".join(str(getattr(event, name, "") or "").strip() for name in (
        "event_name", "description", "food_requirements", "dietary_preferences", "special_instructions",
    )).strip()
    per_attendee = (budget / Decimal(attendees)) if budget is not None and valid_attendees else None
    return {
        "event_id": getattr(event, "id", None),
        "event_name": getattr(event, "event_name", None),
        "description": getattr(event, "description", None),
        "event_date": getattr(event, "event_date", None),
        "start_time": getattr(event, "start_time", None),
        "end_time": getattr(event, "end_time", None),
        "expected_attendees": attendees if valid_attendees else None,
        "food_requirements": getattr(event, "food_requirements", None),
        "dietary_preferences": getattr(event, "dietary_preferences", None),
        "special_instructions": getattr(event, "special_instructions", None),
        "campus_location": getattr(event, "campus_location", None),
        "venue": getattr(event, "venue", None),
        "budget": budget,
        "budget_per_attendee": per_attendee,
        "requirement_text": requirement_text,
    }


def food_text_similarity(event_text: str | None, restaurant_text: str | None) -> tuple[float | None, str]:
    left, right = normalize_text(event_text), normalize_text(restaurant_text)
    if not left or not right:
        return None, "unknown"
    try:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=3000)
        matrix = vectorizer.fit_transform([left, right])
        value = float(cosine_similarity(matrix[0], matrix[1])[0, 0])
        if isfinite(value):
            return min(1.0, max(0.0, value)), "tfidf_cosine"
    except (ValueError, FloatingPointError):
        pass
    left_words, right_words = set(left.split()), set(right.split())
    union = left_words | right_words
    if not union:
        return None, "unknown"
    return len(left_words & right_words) / len(union), "keyword_jaccard"


def location_compatibility(event_location: str | None, restaurant_location: str | None) -> float | None:
    event_norm, restaurant_norm = normalize_text(event_location), normalize_text(restaurant_location)
    if not event_norm or not restaurant_norm:
        return None
    return 1.0 if event_norm == restaurant_norm else 0.0


def budget_compatibility(quoted_amount: Any, event_budget: Any) -> tuple[float | None, str]:
    try:
        amount, budget = Decimal(str(quoted_amount)), Decimal(str(event_budget))
    except (InvalidOperation, TypeError, ValueError):
        return None, "unknown"
    if not amount.is_finite() or not budget.is_finite() or amount < 0 or budget < 0:
        return None, "unknown"
    if amount > budget:
        return 0.0, "over_budget"
    if budget == 0:
        return (1.0, "within_budget") if amount == 0 else (0.0, "over_budget")
    return float(max(Decimal(0), min(Decimal(1), Decimal(1) - amount / budget))), "within_budget"


def capacity_compatibility(offered_quantity: Any, required_quantity: Any) -> float | None:
    try:
        offered, required = Decimal(str(offered_quantity)), Decimal(str(required_quantity))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not offered.is_finite() or not required.is_finite() or offered < 0 or required <= 0:
        return None
    return float(max(Decimal(0), min(Decimal(1), offered / required)))


def historical_performance(completed_orders: int, *, min_samples: int = MIN_PERFORMANCE_ORDERS) -> float | None:
    if completed_orders < min_samples:
        return None
    return min(1.0, completed_orders / PERFORMANCE_ORDER_SATURATION)


def analyze_current_quotation(*, event: Any, quotation: Any, now) -> dict[str, Any]:
    """Validate current-event quote scope and expose only supported evidence."""
    request = getattr(quotation, "request", None)
    reason = None
    if getattr(quotation, "event_id", None) != getattr(event, "id", None):
        reason = "Quotation does not belong to this event."
    elif getattr(quotation, "status", None) not in {"submitted", "under_review"}:
        reason = "Quotation status is not active."
    elif request is None:
        reason = "Legacy quotation has no linked scope details."
    elif (request.event_id != event.id or request.organizer_id != event.organizer_id
          or request.restaurant_id != quotation.restaurant_id):
        reason = "Quotation request ownership or event scope does not match."
    elif getattr(request, "status", None) not in {"submitted", "under_review"}:
        reason = "Quotation request is not in an active review state."
    elif request.event_date != event.event_date:
        reason = "Quotation request date does not match the event."
    elif not isinstance(event.expected_attendees, int) or event.expected_attendees <= 0:
        reason = "Event attendee count is unavailable for scope comparison."
    elif request.number_of_attendees != event.expected_attendees:
        reason = "Quotation attendee scope does not match the event."

    amount = getattr(quotation, "quoted_amount", None)
    unit_price = getattr(quotation, "price_per_unit", None)
    quantity = getattr(quotation, "quantity_offered", None)
    charges = getattr(quotation, "additional_charges", None)
    pricing_unit = getattr(quotation, "pricing_unit", None)
    capacity_comparable = reason is None
    budget_comparable = reason is None
    required_quantity = None
    if reason is None:
        try:
            amount_d, unit_d, charges_d = Decimal(str(amount)), Decimal(str(unit_price)), Decimal(str(charges))
            if (not amount_d.is_finite() or not unit_d.is_finite() or not charges_d.is_finite()
                    or amount_d < 0 or unit_d < 0 or charges_d < 0 or not isinstance(quantity, int) or quantity <= 0):
                reason = "Quotation contains invalid price or quantity fields."
            elif pricing_unit not in {"per_person", "per_item"}:
                reason = "Quotation unit is unavailable for scope comparison."
            elif abs(amount_d - (unit_d * quantity + charges_d)) > Decimal("0.01"):
                reason = "Quotation total does not match its unit price, quantity and charges."
            elif pricing_unit == "per_item":
                required_quantities = request.required_quantities or {}
                if (not isinstance(required_quantities, dict) or not required_quantities
                        or any(not isinstance(value, int) or isinstance(value, bool) or value <= 0 for value in required_quantities.values())):
                    reason = "Quotation item quantities cannot be verified against the request."
                else:
                    required_quantity = sum(required_quantities.values())
                    budget_comparable = quantity >= required_quantity
            elif pricing_unit == "per_person":
                required_quantity = event.expected_attendees
                budget_comparable = quantity >= required_quantity
            valid_until = getattr(quotation, "valid_until", None)
            if reason is None and valid_until is not None:
                if valid_until.tzinfo is None:
                    valid_until = valid_until.replace(tzinfo=timezone.utc).astimezone(now.tzinfo)
                if valid_until <= now:
                    reason = "Quotation has expired."
                    capacity_comparable = False
                    budget_comparable = False
        except (InvalidOperation, TypeError, ValueError, OverflowError):
            reason = "Quotation contains invalid price or quantity fields."
            capacity_comparable = False
            budget_comparable = False

    if reason is not None:
        capacity_comparable = False
        budget_comparable = False
    scope_compatible = reason is None
    return {
        "quotation_id": getattr(quotation, "id", None),
        "status": getattr(quotation, "status", None),
        "quoted_amount": amount,
        "quantity_offered": quantity,
        "pricing_unit": pricing_unit,
        "valid_until": getattr(quotation, "valid_until", None),
        "scope_compatible": scope_compatible,
        "capacity_comparable": capacity_comparable and required_quantity is not None,
        "budget_comparable": budget_comparable and required_quantity is not None,
        "required_quantity": required_quantity,
        "scope_note": "Linked current-event request and quote quantities were checked." if scope_compatible else reason,
        "currency_assumption": "Numeric amounts are compared under the application's shared currency convention; no currency code is stored.",
        "additional_charges": charges,
    }


def score_match(components: dict[str, float | None], weights: dict[str, float] | None = None) -> dict[str, Any]:
    weights = weights or DEFAULT_WEIGHTS
    valid_weights: dict[str, float] = {}
    for name, raw_weight in weights.items():
        try:
            weight = float(raw_weight)
        except (TypeError, ValueError):
            continue
        if isfinite(weight) and weight > 0:
            valid_weights[name] = weight
    available: dict[str, float] = {}
    for name, value in components.items():
        try:
            score, weight = float(value), valid_weights.get(name, 0.0)
        except (TypeError, ValueError):
            continue
        if value is None or not isfinite(score) or not isfinite(weight) or weight <= 0:
            continue
        available[name] = min(1.0, max(0.0, score))
    evidence_weight = sum(valid_weights[name] for name in available)
    total_weight = sum(valid_weights.values())
    if not available or evidence_weight <= 0 or total_weight <= 0:
        return {"matching_score": None, "evidence_coverage": 0.0, "evidence_adjusted_rank": None,
                "component_scores": {}, "ranking_strategy": "unscored"}
    matching_score = sum(available[name] * valid_weights[name] for name in available) / evidence_weight
    matching_score = min(1.0, max(0.0, matching_score))
    coverage = min(1.0, max(0.0, evidence_weight / total_weight))
    return {"matching_score": round(matching_score * 100, 2), "evidence_coverage": round(coverage, 4),
            "evidence_adjusted_rank": round(matching_score * coverage * 100, 4),
            "component_scores": {name: round(value, 4) for name, value in available.items()},
            "ranking_strategy": "evidence_weighted"}
