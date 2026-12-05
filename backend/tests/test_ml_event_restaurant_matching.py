import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.ml.event_restaurant_matching import (
    analyze_current_quotation,
    budget_compatibility,
    capacity_compatibility,
    food_text_similarity,
    historical_performance,
    location_compatibility,
    score_match,
)


class EventRestaurantMatchingUnitTests(unittest.TestCase):
    def test_food_text_and_location_evidence(self):
        score, method = food_text_similarity("vegetarian rice lunch", "rice and vegetable meals")
        self.assertGreater(score, 0)
        self.assertEqual(method, "tfidf_cosine")
        self.assertEqual(food_text_similarity("", "rice"), (None, "unknown"))
        self.assertEqual(location_compatibility("North Campus!", "north campus"), 1)
        self.assertEqual(location_compatibility("North", "South"), 0)
        self.assertIsNone(location_compatibility(None, "South"))

    def test_budget_capacity_and_performance_are_bounded(self):
        self.assertEqual(budget_compatibility(Decimal("50"), Decimal("100")), (0.5, "within_budget"))
        self.assertEqual(budget_compatibility(101, 100), (0.0, "over_budget"))
        self.assertEqual(capacity_compatibility(120, 100), 1.0)
        self.assertEqual(capacity_compatibility(50, 100), 0.5)
        self.assertIsNone(capacity_compatibility(10, 0))
        self.assertIsNone(historical_performance(2))
        self.assertEqual(historical_performance(3), 0.6)

    def test_quote_scope_and_price_arithmetic(self):
        now = datetime.now().astimezone()
        event = SimpleNamespace(id=7, organizer_id=2, expected_attendees=10, event_date=date.today())
        request = SimpleNamespace(event_id=7, organizer_id=2, restaurant_id=4, event_date=date.today(),
                                  number_of_attendees=10, required_quantities={"lunch": 10}, status="submitted")
        quote = SimpleNamespace(id=9, event_id=7, restaurant_id=4, status="submitted", request=request,
                                quoted_amount=Decimal("100"), price_per_unit=Decimal("10"),
                                quantity_offered=10, additional_charges=Decimal("0"),
                                pricing_unit="per_person", valid_until=now + timedelta(hours=1))
        evidence = analyze_current_quotation(event=event, quotation=quote, now=now)
        self.assertTrue(evidence["scope_compatible"])
        self.assertTrue(evidence["budget_comparable"])
        quote.quoted_amount = Decimal("99")
        self.assertFalse(analyze_current_quotation(event=event, quotation=quote, now=now)["scope_compatible"])

    def test_missing_scores_renormalize_and_invalid_weights_are_ignored(self):
        result = score_match({"food_compatibility": 0.5, "budget_compatibility": None})
        self.assertEqual(result["matching_score"], 50)
        self.assertEqual(result["evidence_coverage"], 0.3)
        self.assertIsNone(score_match({"x": None})["matching_score"])


if __name__ == "__main__":
    unittest.main()
