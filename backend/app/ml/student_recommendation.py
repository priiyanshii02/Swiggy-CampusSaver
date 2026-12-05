"""Deterministic, explainable content signals and ranking for food listings."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from math import isfinite
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


DEFAULT_WEIGHTS = {
    "food_preference": 0.30,
    "budget_compatibility": 0.25,
    "campus_location_compatibility": 0.20,
    "discount_attractiveness": 0.15,
    "pickup_urgency": 0.10,
}
MIN_PERSONALIZED_BOOKINGS = 2
URGENCY_HORIZON_MINUTES = 24 * 60


def _clean(value: Any) -> str:
    return str(value).strip().casefold() if value is not None else ""


@dataclass
class StudentPreferenceProfile:
    completed_booking_count: int = 0
    usable_content_booking_count: int = 0
    category_counts: Counter = field(default_factory=Counter)
    food_name_counts: Counter = field(default_factory=Counter)
    restaurant_counts: Counter = field(default_factory=Counter)
    price_snapshots: list[float] = field(default_factory=list)
    content_documents: list[str] = field(default_factory=list)

    @property
    def sufficient_history(self) -> bool:
        return self.usable_content_booking_count >= MIN_PERSONALIZED_BOOKINGS

    @property
    def historical_price_center(self) -> float | None:
        if not self.price_snapshots:
            return None
        return float(np.median(np.asarray(self.price_snapshots, dtype=float)))


def build_preference_profile(history_rows: list[dict[str, Any]]) -> StudentPreferenceProfile:
    """Build preferences from completed rows; missing listing fields are safe."""
    profile = StudentPreferenceProfile()
    for row in history_rows:
        if _clean(row.get("status")) != "completed":
            continue
        profile.completed_booking_count += 1
        category = _clean(row.get("category"))
        food_name = _clean(row.get("food_name"))
        description = _clean(row.get("description"))
        restaurant_name = _clean(row.get("restaurant_name"))
        restaurant_id = row.get("restaurant_id")
        if category:
            profile.category_counts[category] += 1
        if food_name:
            profile.food_name_counts[food_name] += 1
        if restaurant_id is not None:
            profile.restaurant_counts[int(restaurant_id)] += 1
        price = row.get("unit_price")
        if price is not None:
            try:
                amount = float(price)
                if np.isfinite(amount) and amount >= 0:
                    profile.price_snapshots.append(amount)
            except (TypeError, ValueError):
                pass
        document = " ".join(part for part in (food_name, description, category, restaurant_name) if part)
        if document:
            profile.usable_content_booking_count += 1
            profile.content_documents.append(document)
    return profile


def _category_fallback(profile: StudentPreferenceProfile, category: Any) -> float | None:
    category = _clean(category)
    if not category or not profile.category_counts:
        return None
    largest = max(profile.category_counts.values())
    return min(1.0, profile.category_counts.get(category, 0) / largest)


def content_similarity_scores(profile: StudentPreferenceProfile,
                              candidates: list[dict[str, Any]]) -> tuple[list[float | None], str]:
    """TF-IDF cosine similarity with normalized category-frequency fallback."""
    candidate_docs = [" ".join(part for part in (
        _clean(row.get("food_name")), _clean(row.get("description")), _clean(row.get("category")),
        _clean(row.get("restaurant_name"))) if part)
        for row in candidates]
    scores: list[float | None] = [None] * len(candidates)
    if profile.content_documents and any(candidate_docs):
        try:
            vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000)
            matrix = vectorizer.fit_transform([" ".join(profile.content_documents), *candidate_docs])
            similarities = cosine_similarity(matrix[1:], matrix[0]).ravel()
            for index, value in enumerate(similarities):
                score = float(value)
                scores[index] = min(1.0, max(0.0, score)) if isfinite(score) else None
            return scores, "tfidf_cosine"
        except (ValueError, FloatingPointError):
            pass
    fallback = [_category_fallback(profile, row.get("category")) for row in candidates]
    if any(value is not None for value in fallback):
        return fallback, "category_frequency"
    return scores, "none"


def score_recommendations(*, profile: StudentPreferenceProfile, candidates: list[dict[str, Any]],
                          now, filters: dict[str, Any] | None = None,
                          weights: dict[str, float] | None = None) -> list[dict[str, Any]]:
    """Score each already-eligible candidate and add supported explanations.

    Missing components are removed from the denominator. The final score is
    the weighted mean of available normalized components times 100.
    """
    filters = filters or {}
    weights = weights or DEFAULT_WEIGHTS
    content_scores, content_method = content_similarity_scores(profile, candidates)
    rows = []
    now = now
    for index, candidate in enumerate(candidates):
        components: dict[str, float] = {}
        reasons: list[str] = []
        food_score = content_scores[index]
        if food_score is None and filters.get("category"):
            food_score = 1.0 if _clean(candidate.get("category")) == _clean(filters["category"]) else 0.0
        if food_score is not None:
            components["food_preference"] = food_score
            if profile.category_counts.get(_clean(candidate.get("category")), 0):
                reasons.append("Matches a category from your completed booking history.")
            elif content_method == "tfidf_cosine" and food_score >= 0.25:
                reasons.append("Food name or description is similar to items in your completed booking history.")
            elif filters.get("category"):
                reasons.append("Matches your selected food category.")

        price = float(candidate["discounted_price"])
        max_price = filters.get("max_price")
        if max_price is not None:
            budget = float(max_price)
            components["budget_compatibility"] = (1.0 if price == 0 else max(0.0, min(1.0, 1.0 - price / budget))) if budget > 0 else (1.0 if price == 0 else 0.0)
            reasons.append("Within your selected maximum budget.")
        elif profile.historical_price_center is not None:
            center = profile.historical_price_center
            components["budget_compatibility"] = max(0.0, 1.0 - abs(price - center) / max(center, 1.0))

        requested_location = _clean(filters.get("campus_location"))
        candidate_location = _clean(candidate.get("campus_location"))
        if requested_location:
            components["campus_location_compatibility"] = 1.0 if candidate_location == requested_location else 0.75
            reasons.append("Matches your selected campus location.")

        regular = float(candidate["regular_price"])
        discount_pct = ((regular - price) / regular * 100.0) if regular > 0 else 0.0
        components["discount_attractiveness"] = min(1.0, max(0.0, discount_pct / 100.0))
        if discount_pct >= 20:
            reasons.append(f"Offers a {discount_pct:.0f}% discount from its regular price.")

        deadline = candidate["pickup_deadline"]
        remaining_minutes = max(0.0, (deadline - now).total_seconds() / 60.0)
        components["pickup_urgency"] = min(1.0, max(0.0, 1.0 - remaining_minutes / URGENCY_HORIZON_MINUTES))
        if remaining_minutes <= 60:
            reasons.append("Pickup closes within the next hour.")

        components = {name: min(1.0, max(0.0, float(value))) for name, value in components.items()
                      if isfinite(float(value))}
        active_weights = {}
        for name in components:
            if name not in weights:
                continue
            weight = float(weights[name])
            if isfinite(weight) and weight > 0:
                active_weights[name] = weight
        denominator = sum(active_weights.values())
        score = sum(components[name] * active_weights[name] for name in active_weights) / denominator if denominator else 0.0
        if not isfinite(score):
            score = 0.0
        if not reasons:
            reasons.append("Ranked using available food, discount, and pickup information.")
        rows.append({**candidate, "recommendation_score": round(min(100.0, max(0.0, score * 100.0)), 2),
                     "component_scores": {key: round(float(value), 4) for key, value in components.items()},
                     "recommendation_reasons": reasons, "content_method": content_method})
    rows.sort(key=lambda row: (-row["recommendation_score"], -row["discount_percentage"],
                               row["pickup_date"], row["pickup_end_time"], row["listing_id"]))
    return rows
