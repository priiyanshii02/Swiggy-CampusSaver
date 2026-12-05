import unittest
from datetime import date, timedelta

import pandas as pd
from app.ml.demand_forecasting import _walk_forward_predictions
from app.ml.evaluation import chronological_partitions
from app.ml.dataset_audit import audit_dataset
from app.ml.ranking_metrics import ndcg_at_k, precision_at_k, recall_at_k


class EvaluationPipelineTests(unittest.TestCase):
    def test_chronological_partitions_keep_same_date_rows_together(self):
        dates = [date(2025, 1, 1) + timedelta(days=i) for i in range(40)]
        frame = pd.DataFrame({"local_date": dates * 2, "restaurant_id": [1] * 40 + [2] * 40})
        result = chronological_partitions(frame)
        self.assertEqual(result["status"], "ok")
        sets = [set(result[name].local_date) for name in ("training", "validation", "testing")]
        self.assertFalse(sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
        self.assertEqual(len(result["training"]), result["training"].local_date.nunique() * 2)

    def test_small_chronology_is_explicitly_insufficient(self):
        frame = pd.DataFrame({"local_date": [date(2025, 1, 1)]})
        self.assertEqual(chronological_partitions(frame)["status"], "insufficient_data")

    def test_audit_reports_bad_targets_and_synthetic_label(self):
        frame = pd.DataFrame({"restaurant_id": [1, 1], "local_date": ["2025-01-01", "2025-01-01"],
                              "daily_booked_quantity": [2, -1]})
        audit = audit_dataset(frame, kind="demand", source="synthetic")
        self.assertEqual(audit["invalid_target_count"], 1)
        self.assertEqual(audit["duplicate_restaurant_date_count"], 1)
        self.assertTrue(audit["demonstration_only"])

    def test_ranking_metrics(self):
        ranked, relevant = ["a", "b", "c"], {"a", "c"}
        self.assertAlmostEqual(precision_at_k(ranked, relevant, 3), 2 / 3)
        self.assertEqual(recall_at_k(ranked, relevant, 2), .5)
        self.assertGreater(ndcg_at_k(ranked, {"a": 2, "c": 1}, 3), 0)
        self.assertIsNone(recall_at_k(ranked, set(), 3))

    def test_recursive_predictions_batch_by_date_without_using_future_targets(self):
        class EchoModel:
            def __init__(self):
                self.batch_sizes = []

            def predict(self, features):
                self.batch_sizes.append(len(features))
                return features["lag_1"].to_numpy() + 1

        start = date(2025, 1, 1)
        train = pd.DataFrame([{"restaurant_id": rid, "local_date": start + timedelta(days=offset),
                               "daily_booked_quantity": float(offset + rid)}
                              for rid in (1, 2) for offset in range(7)])
        test = pd.DataFrame([{"restaurant_id": rid, "local_date": start + timedelta(days=7 + offset),
                              "daily_booked_quantity": 9999.0}
                             for rid in (1, 2) for offset in range(3)])
        model = EchoModel()
        actual, predicted = _walk_forward_predictions(model, train, test, baseline=False)
        self.assertEqual(model.batch_sizes, [2, 2, 2])
        self.assertEqual(predicted, [8, 9, 9, 10, 10, 11])
        self.assertTrue(all(value < 9999 for value in predicted))


if __name__ == "__main__":
    unittest.main()
