import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from app.ml.student_recommendation import (DEFAULT_WEIGHTS, StudentPreferenceProfile,
    build_preference_profile, content_similarity_scores, score_recommendations)


NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def candidate(listing_id=1, *, name="Vegetable biryani", description="Spiced rice meal", category="meals",
              regular=Decimal("100"), discounted=Decimal("70"), deadline=None, **more):
    return {"listing_id": listing_id, "food_name": name, "description": description, "category": category,
        "discounted_price": discounted, "regular_price": regular,
        "discount_percentage": float((regular - discounted) / regular * 100) if regular else 0,
        "pickup_deadline": deadline or NOW + timedelta(hours=12), "pickup_date": (deadline or NOW).date(),
        "pickup_end_time": (deadline or NOW).time(), **more}


class StudentRecommendationMLTests(unittest.TestCase):
    def test_profile_uses_completed_bookings_and_snapshot_prices_only(self):
        profile = build_preference_profile([
            {"status": "completed", "category": "Meals", "food_name": "Rice bowl", "description": "Warm food", "restaurant_id": 4, "unit_price": Decimal("8.50")},
            {"status": "completed", "category": "meals", "food_name": None, "description": None, "restaurant_id": 4, "unit_price": None},
            {"status": "cancelled", "category": "desserts", "food_name": "Cake", "restaurant_id": 7, "unit_price": 1},
            {"status": "no_show", "category": "snacks", "food_name": "Chips", "restaurant_id": 8, "unit_price": 2},
        ])
        self.assertEqual(profile.completed_booking_count, 2)
        self.assertEqual(profile.category_counts, {"meals": 2})
        self.assertEqual(profile.restaurant_counts, {4: 2})
        self.assertEqual(profile.historical_price_center, 8.5)
        self.assertTrue(profile.sufficient_history)

    def test_empty_history_is_cold_start_and_missing_listing_fields_are_safe(self):
        profile = build_preference_profile([])
        self.assertFalse(profile.sufficient_history)
        self.assertEqual(profile.historical_price_center, None)
        profile = build_preference_profile([{"status": "completed", "category": None, "food_name": None, "description": None, "unit_price": "bad"}])
        self.assertEqual(profile.category_counts, {})
        self.assertEqual(profile.price_snapshots, [])
        self.assertEqual(content_similarity_scores(profile, [candidate()])[0], [None])

    def test_tfidf_cosine_and_empty_vocabulary_category_fallback(self):
        profile = build_preference_profile([
            {"status": "completed", "category": "meals", "food_name": "vegetable biryani", "description": "spiced rice"},
            {"status": "completed", "category": "meals", "food_name": "vegetable pulao", "description": "spiced rice"},
        ])
        scores, method = content_similarity_scores(profile, [
            candidate(1, name="vegetable biryani", description="spiced rice"),
            candidate(2, name="lemon iced tea", description="cold drink", category="beverages"),
        ])
        self.assertEqual(method, "tfidf_cosine")
        self.assertGreater(scores[0], scores[1])
        stopword_profile = build_preference_profile([{"status": "completed", "category": "meals", "food_name": "biryani", "description": "spiced rice"}])
        with patch("app.ml.student_recommendation.TfidfVectorizer.fit_transform", side_effect=ValueError("empty vocabulary")):
            fallback, method = content_similarity_scores(stopword_profile, [candidate(name="the and", description="is on")])
        self.assertEqual(method, "category_frequency")
        self.assertEqual(fallback, [1.0])

    def test_missing_component_weights_redistribute_and_scores_stay_normalized(self):
        cold = StudentPreferenceProfile()
        row = candidate(regular=Decimal("100"), discounted=Decimal("50"), deadline=NOW + timedelta(hours=12))
        scored = score_recommendations(profile=cold, candidates=[row], now=NOW)[0]
        self.assertEqual(scored["recommendation_score"], 50.0)
        self.assertEqual(set(scored["component_scores"]), {"discount_attractiveness", "pickup_urgency"})
        self.assertGreaterEqual(scored["recommendation_score"], 0)
        self.assertLessEqual(scored["recommendation_score"], 100)

    def test_filters_components_budget_location_zero_price_and_deterministic_ties(self):
        profile = build_preference_profile([])
        first = candidate(2, regular=Decimal("0"), discounted=Decimal("0"), campus_location="North Campus")
        second = candidate(1, regular=Decimal("100"), discounted=Decimal("80"), campus_location="North Campus")
        filter_values = {"category": "meals", "max_price": Decimal("90"), "campus_location": "North"}
        ranked = score_recommendations(profile=profile, candidates=[first, second], now=NOW, filters=filter_values)
        self.assertIn("budget_compatibility", ranked[0]["component_scores"])
        self.assertIn("campus_location_compatibility", ranked[0]["component_scores"])
        self.assertIn("food_preference", ranked[0]["component_scores"])
        self.assertEqual(ranked[0]["discount_percentage"], 0)
        again = score_recommendations(profile=profile, candidates=[second, first], now=NOW, filters=filter_values)
        self.assertEqual([row["listing_id"] for row in ranked], [row["listing_id"] for row in again])
        self.assertEqual(score_recommendations(profile=profile, candidates=[], now=NOW), [])


if __name__ == "__main__":
    unittest.main()
