import json
import tempfile
import unittest
from pathlib import Path

from app.ml.demand_forecasting import FEATURE_NAMES as DEMAND_FEATURES, MODEL_VERSION as DEMAND_VERSION
from app.ml.surplus_prediction import FEATURE_NAMES as SURPLUS_FEATURES, MODEL_VERSION as SURPLUS_VERSION
from app.services.model_monitoring_service import (
    DEMAND_EVALUATION_SCOPE, DEMAND_SEMANTICS, SURPLUS_EVALUATION_SCOPE,
    SURPLUS_SEMANTICS, get_model_monitoring,
)


class ModelMonitoringTests(unittest.TestCase):
    def _metadata(self, family, version, features, source="synthetic", *, mae=1.25):
        metrics = {"mae": mae, "rmse": 2.5, "r2": 0.4, "scored_samples": 12}
        return {
            "model_version": version,
            "model_type": "random_forest",
            "training_timestamp": "2026-12-01T10:00:00+00:00",
            "dataset_source": source,
            "demonstration_only": source == "synthetic",
            "training_date_range": {"start": "2026-01-01", "end": "2026-01-31"},
            "testing_date_range": {"start": "2026-02-01", "end": "2026-02-12"},
            "training_sample_count": 31,
            "testing_sample_count": 12,
            "feature_names": features,
            "comparison_metrics": {"historical_mean": metrics, "random_forest": metrics},
            "selected_metrics": metrics,
            "evaluation_scope": DEMAND_EVALUATION_SCOPE if family == "demand" else SURPLUS_EVALUATION_SCOPE,
            "forecast_semantics": DEMAND_SEMANTICS if family == "demand" else SURPLUS_SEMANTICS,
        }

    def _write_model(self, root, family, source, metadata):
        directory = Path(root) / family / source
        directory.mkdir(parents=True)
        (directory / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        (directory / "model.joblib").write_bytes(b"intentionally-not-a-deserializable-model")
        return directory

    def test_sources_are_separate_metadata_validated_and_never_deserialized(self):
        with tempfile.TemporaryDirectory() as directory:
            self._write_model(directory, "demand", "synthetic",
                self._metadata("demand", DEMAND_VERSION, DEMAND_FEATURES))
            result = get_model_monitoring(root=Path(directory))
            demand_actual = next(model for model in result["models"] if model["model_name"] == "demand_forecasting" and model["dataset_source"] == "actual")
            demand_synthetic = next(model for model in result["models"] if model["model_name"] == "demand_forecasting" and model["dataset_source"] == "synthetic")
            self.assertEqual(demand_actual["availability_status"], "artifact_missing")
            self.assertFalse(demand_actual["demonstration_only"])
            self.assertTrue(demand_synthetic["artifact_available"])
            self.assertTrue(demand_synthetic["metadata_valid"])
            self.assertTrue(demand_synthetic["demonstration_only"])
            self.assertEqual(demand_synthetic["baseline_metrics"]["mae"], 1.25)
            self.assertEqual(demand_synthetic["training_sample_count"], 31)
            self.assertFalse(demand_synthetic["serialized_artifact_deserialized"])
            self.assertEqual(len(result["models"]), 7)
            self.assertFalse(result["training_performed"])

    def test_malformed_or_inconsistent_metadata_is_reported_without_failing_other_models(self):
        with tempfile.TemporaryDirectory() as directory:
            bad = self._metadata("surplus", SURPLUS_VERSION, SURPLUS_FEATURES)
            bad["dataset_source"] = "actual"
            self._write_model(directory, "surplus", "synthetic", bad)
            metadata_file = Path(directory) / "demand" / "synthetic" / "metadata.json"
            metadata_file.parent.mkdir(parents=True)
            metadata_file.write_text("{broken json", encoding="utf-8")
            result = get_model_monitoring(root=Path(directory))
            surplus = next(model for model in result["models"] if model["model_name"] == "surplus_quantity_prediction" and model["dataset_source"] == "synthetic")
            demand = next(model for model in result["models"] if model["model_name"] == "demand_forecasting" and model["dataset_source"] == "synthetic")
            self.assertEqual(surplus["availability_status"], "metadata_invalid")
            self.assertFalse(surplus["metadata_valid"])
            self.assertEqual(demand["availability_status"], "metadata_invalid")
            self.assertEqual(len(result["models"]), 7)

    def test_heuristics_report_configuration_without_training_accuracy(self):
        result = get_model_monitoring()
        pricing = next(model for model in result["models"] if model["model_name"] == "dynamic_pricing")
        recommendations = next(model for model in result["models"] if model["model_name"] == "student_recommendations")
        matching = next(model for model in result["models"] if model["model_name"] == "event_restaurant_matching")
        self.assertEqual(pricing["model_type"], "rule_based_pricing")
        self.assertFalse(pricing["configuration"]["forecast_adjustments_enabled"])
        self.assertIsNone(pricing["selected_metrics"])
        self.assertEqual(recommendations["configuration"]["minimum_personalized_bookings"], 2)
        self.assertEqual(matching["configuration"]["candidate_limit"], 300)
        self.assertIsNone(matching["training_sample_count"])


if __name__ == "__main__":
    unittest.main()
