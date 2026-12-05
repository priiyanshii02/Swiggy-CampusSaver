"""Read-only event restaurant matching from verified records and text evidence."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.ml.event_restaurant_matching import (
    DEFAULT_WEIGHTS,
    analyze_current_quotation,
    budget_compatibility,
    capacity_compatibility,
    extract_event_requirements,
    food_text_similarity,
    historical_performance,
    location_compatibility,
    score_match,
)
from app.models.event import CampusEvent
from app.models.event_order import EventOrder
from app.models.listing import FoodListing
from app.models.quotation import RestaurantQuotation
from app.models.quotation_request import QuotationRequest
from app.models.restaurant import RestaurantProfile
from app.services.pickup_schedule import campus_now

CANDIDATE_LIMIT = 300
MAX_LIMIT = 50
CURRENT_QUOTE_STATUSES = {"submitted", "under_review"}


def _historical_evidence(db: Session, restaurant_ids: list[int], event_id: int, attendees: int):
    if not restaurant_ids:
        return {}, {}
    counts = db.query(EventOrder.restaurant_id, func.count(EventOrder.id)).filter(
        EventOrder.restaurant_id.in_(restaurant_ids), EventOrder.event_id != event_id,
        EventOrder.status == "completed",
    ).group_by(EventOrder.restaurant_id).all()
    performance_counts = {int(restaurant_id): int(count) for restaurant_id, count in counts}
    capacity_rows = db.query(
        EventOrder.restaurant_id, func.max(RestaurantQuotation.quantity_offered),
    ).join(RestaurantQuotation, RestaurantQuotation.id == EventOrder.accepted_quotation_id).join(
        QuotationRequest, QuotationRequest.id == RestaurantQuotation.request_id,
    ).filter(
        EventOrder.restaurant_id.in_(restaurant_ids), EventOrder.event_id != event_id,
        EventOrder.status == "completed", RestaurantQuotation.pricing_unit == "per_person",
        RestaurantQuotation.quantity_offered.is_not(None),
        QuotationRequest.number_of_attendees == RestaurantQuotation.quantity_offered,
        QuotationRequest.number_of_attendees > 0,
    ).group_by(EventOrder.restaurant_id).all()
    historical_capacity = {int(restaurant_id): int(quantity) for restaurant_id, quantity in capacity_rows if attendees > 0}
    return performance_counts, historical_capacity


def _quote_public_info(quote: RestaurantQuotation, evidence: dict[str, Any], budget_status: str):
    return {
        "quotation_id": quote.id,
        "status": quote.status,
        "quoted_amount": quote.quoted_amount,
        "quantity_offered": evidence["quantity_offered"],
        "pricing_unit": evidence["pricing_unit"],
        "valid_until": evidence["valid_until"],
        "scope_compatible": evidence["scope_compatible"],
        "budget_comparable": evidence["budget_comparable"],
        "budget_status": budget_status,
        "scope_note": evidence["scope_note"],
        "currency_assumption": evidence["currency_assumption"],
    }


def get_event_restaurant_matches(*, event_id: int, organizer_id: int, db: Session,
        campus_location: str | None = None, restaurant_id: int | None = None,
        limit: int = 10, offset: int = 0, now: datetime | None = None) -> dict[str, Any]:
    if limit < 1 or limit > MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    if offset < 0 or offset > 10000:
        raise ValueError("offset must be between 0 and 10000")
    if restaurant_id is not None and restaurant_id <= 0:
        raise ValueError("restaurant_id must be positive")
    if campus_location is not None:
        campus_location = campus_location.strip()
        if not campus_location:
            raise ValueError("campus_location cannot be blank")
    local_now = campus_now(now)

    event = db.query(CampusEvent).filter(
        CampusEvent.id == event_id, CampusEvent.organizer_id == organizer_id,
    ).first()
    if event is None:
        raise HTTPException(status_code=404, detail="Campus event not found")
    if event.status != "open":
        raise HTTPException(status_code=409, detail="Restaurant matching is available only for open events")
    if event.event_date < local_now.date():
        raise HTTPException(status_code=409, detail="Past events cannot receive restaurant matches")
    if db.query(EventOrder.id).filter(EventOrder.event_id == event.id).first() is not None:
        raise HTTPException(status_code=409, detail="This event already has an accepted quotation")

    requirements = extract_event_requirements(event)
    query = db.query(RestaurantProfile).filter(RestaurantProfile.approval_status == "approved")
    if campus_location:
        query = query.filter(RestaurantProfile.campus_location.ilike(f"%{campus_location}%"))
    if restaurant_id is not None:
        query = query.filter(RestaurantProfile.id == restaurant_id)
    total_eligible = query.order_by(None).count()
    restaurants = query.order_by(RestaurantProfile.restaurant_name.asc(), RestaurantProfile.id.asc()).limit(CANDIDATE_LIMIT).all()
    candidate_ids = [restaurant.id for restaurant in restaurants]

    food_by_restaurant: dict[int, list[str]] = {rid: [] for rid in candidate_ids}
    if candidate_ids:
        listing_rows = db.query(FoodListing.restaurant_id, FoodListing.food_name, FoodListing.category,
                                FoodListing.description).filter(FoodListing.restaurant_id.in_(candidate_ids)).order_by(FoodListing.id.asc()).all()
        for rid, name, category, description in listing_rows:
            food_by_restaurant[int(rid)].append(" ".join(str(value).strip() for value in (name, category, description) if value))

    quotes_by_restaurant: dict[int, list[RestaurantQuotation]] = {rid: [] for rid in candidate_ids}
    if candidate_ids:
        quotes = db.query(RestaurantQuotation).options(joinedload(RestaurantQuotation.request)).filter(
            RestaurantQuotation.event_id == event.id,
            RestaurantQuotation.restaurant_id.in_(candidate_ids),
            RestaurantQuotation.status.in_(CURRENT_QUOTE_STATUSES),
        ).order_by(RestaurantQuotation.submission_date.asc(), RestaurantQuotation.id.asc()).all()
        for quote in quotes:
            quotes_by_restaurant.setdefault(quote.restaurant_id, []).append(quote)

    performance_counts, historic_capacity = _historical_evidence(db, candidate_ids, event.id,
        requirements["expected_attendees"] or 0)
    ranked = []
    for restaurant in restaurants:
        rid = restaurant.id
        restaurant_text = " ".join(part for part in ([restaurant.description or ""] + food_by_restaurant.get(rid, [])) if part.strip())
        food_score, food_method = food_text_similarity(requirements["requirement_text"], restaurant_text)
        location_score = location_compatibility(event.campus_location, restaurant.campus_location)

        current_quotes = []
        budget_options = []
        capacity_options = []
        for quote in quotes_by_restaurant.get(rid, []):
            evidence = analyze_current_quotation(event=event, quotation=quote, now=local_now)
            quote_budget_state = "unknown"
            if evidence["budget_comparable"]:
                budget_score, quote_budget_state = budget_compatibility(quote.quoted_amount, requirements["budget"])
                if budget_score is not None:
                    budget_options.append((quote.quoted_amount, budget_score, quote_budget_state))
            if evidence["capacity_comparable"]:
                ratio = capacity_compatibility(evidence["quantity_offered"], evidence["required_quantity"])
                if ratio is not None:
                    capacity_options.append((ratio, evidence["quantity_offered"], evidence["pricing_unit"], "current_event_offer"))
            current_quotes.append(_quote_public_info(quote, evidence, quote_budget_state))

        budget_score = None
        budget_status = "unknown"
        selected_quote = None
        if budget_options:
            selected_quote = min(budget_options, key=lambda item: (item[0], item[2]))
            _, budget_score, budget_status = selected_quote

        if capacity_options:
            capacity_score, capacity_quantity, capacity_unit, capacity_status = max(capacity_options, key=lambda item: item[0])
            capacity_note = "A valid quotation for this event provides explicit quantity and unit evidence; confirm final availability before acceptance."
        elif rid in historic_capacity and requirements["expected_attendees"]:
            capacity_quantity = historic_capacity[rid]
            capacity_unit = "per_person"
            capacity_score = capacity_compatibility(capacity_quantity, requirements["expected_attendees"])
            capacity_status = "historical_demonstration"
            capacity_note = "A completed prior event order recorded this per-person quantity; it does not confirm future availability."
        else:
            capacity_score = None
            capacity_quantity = None
            capacity_unit = None
            capacity_status = "unknown"
            capacity_note = "Current bulk-order capacity requires confirmation."

        completed_count = performance_counts.get(rid, 0)
        performance_score = historical_performance(completed_count)
        components = {
            "food_compatibility": food_score,
            "budget_compatibility": budget_score,
            "capacity_evidence": capacity_score,
            "campus_location_compatibility": location_score,
            "historical_performance": performance_score,
        }
        score_info = score_match(components, DEFAULT_WEIGHTS)
        reasons = []
        missing = []
        if food_score is not None and food_score > 0:
            reasons.append("Restaurant menu text overlaps the event requirements; this is text similarity, not dietary compliance.")
        elif food_score is None:
            missing.append("Restaurant food descriptions or event requirement text are insufficient for comparison.")
        if budget_status == "within_budget":
            reasons.append("A valid, scope-compatible current-event quotation is within the event budget.")
        elif budget_status == "over_budget":
            reasons.append("The valid, scope-compatible current-event quotation exceeds the event budget.")
        else:
            missing.append("No valid, scope-compatible current-event price is available; affordability is unknown.")
        if capacity_status == "current_event_offer":
            reasons.append(f"Current-event quotation explicitly offers {capacity_quantity} {capacity_unit}.")
        elif capacity_status == "historical_demonstration":
            reasons.append(f"A completed prior order records an offer of {capacity_quantity} per person; future capacity is unconfirmed.")
        else:
            missing.append("Current bulk-order capacity requires confirmation.")
        if location_score == 1:
            reasons.append("Normalized campus locations match; delivery coverage is not guaranteed.")
        elif location_score == 0:
            reasons.append("Normalized campus location names differ.")
        else:
            missing.append("Campus location information is incomplete.")
        if performance_score is not None:
            reasons.append(f"Records show {completed_count} previously completed event orders; this is not a reliability guarantee.")
        else:
            missing.append(f"Fewer than {3} completed event orders are available for historical performance evidence.")
        if not current_quotes:
            missing.append("No active quotation has been submitted for this event.")
        if score_info["matching_score"] is None:
            missing.append("No matching components have enough evidence to score this restaurant.")

        ranked.append({
            "restaurant_id": rid, "restaurant_name": restaurant.restaurant_name,
            "description": restaurant.description, "campus_location": restaurant.campus_location,
            **score_info,
            "food_similarity_method": food_method,
            "food_safety_or_dietary_capability_verified": False,
            "budget_compatibility_status": budget_status,
            "selected_budget_quote_id": None if selected_quote is None else next(
                (q["quotation_id"] for q in current_quotes if q["scope_compatible"] and q["budget_comparable"] and q["quoted_amount"] == selected_quote[0]), None),
            "current_event_quotations": current_quotes,
            "capacity_evidence_status": capacity_status,
            "capacity_evidence_quantity": capacity_quantity,
            "capacity_evidence_unit": capacity_unit,
            "capacity_evidence_note": capacity_note,
            "historical_performance": {"completed_order_count": completed_count,
                "minimum_sample_count": 3, "score": performance_score,
                "interpretation": "Past completed-order volume only; no cancellation responsibility or reliability rate is recorded."},
            "matching_reasons": reasons,
            "missing_evidence": missing,
            "advisory_only": True,
        })

    ranked.sort(key=lambda item: (
        item["evidence_adjusted_rank"] is None,
        -(item["evidence_adjusted_rank"] or 0),
        -(item["matching_score"] or 0),
        item["restaurant_name"].casefold(), item["restaurant_id"],
    ))
    total_ranked = len(ranked)
    page = ranked[offset:offset + limit]
    return {
        "event_id": event.id,
        "event_name": event.event_name,
        "event_date": event.event_date,
        "event_status": event.status,
        "event_budget": requirements["budget"],
        "expected_attendees": event.expected_attendees,
        "budget_per_attendee": requirements["budget_per_attendee"],
        "campus_location": event.campus_location,
        "total_eligible_candidates": total_eligible,
        "total_ranked_candidates": total_ranked,
        "limit": limit,
        "offset": offset,
        "returned": len(page),
        "candidate_limit": CANDIDATE_LIMIT,
        "candidate_count": len(restaurants),
        "matching_timestamp": local_now,
        "advisory_information": "Matches are evidence-based ranking suggestions, not confirmed catering availability, dietary compliance, food safety, or guaranteed delivery.",
        "matching_policy": "Sort by matching score × evidence coverage, then matching score, then restaurant name and ID. The evidence adjustment is a ranking heuristic, not a probability.",
        "matches": page,
    }
