import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from app.ml.demand_forecasting import train_and_evaluate
from app.ml.model_registry import ModelUnavailableError, inspect_artifact_status, load_artifact, save_artifact


class ArtifactIntegrityTests(unittest.TestCase):
    def test_checksum_detects_corruption_before_deserialization(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = [{"restaurant_id": 1, "local_date": date(2025, 1, 1) + timedelta(days=i),
                     "daily_booked_quantity": float(i % 5 + 1)} for i in range(70)]
            model_dir = Path(folder) / "demand" / "synthetic"
            save_artifact(train_and_evaluate(pd.DataFrame(rows)), "synthetic", root=Path(folder))
            self.assertEqual(inspect_artifact_status("demand", "synthetic", root=Path(folder))["status"], "valid")
            with (model_dir / "model.joblib").open("ab") as artifact:
                artifact.write(b"corrupt")
            with self.assertRaises(ModelUnavailableError):
                load_artifact("synthetic", root=Path(folder))

    def test_missing_and_invalid_metadata_are_reported_without_loading(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(inspect_artifact_status("demand", "actual", root=Path(folder))["status"], "missing")
            directory = Path(folder) / "demand" / "actual"
            directory.mkdir(parents=True)
            (directory / "model.joblib").write_bytes(b"not deserialized")
            (directory / "metadata.json").write_text("{invalid", encoding="utf-8")
            self.assertEqual(inspect_artifact_status("demand", "actual", root=Path(folder))["status"], "invalid")
            with self.assertRaises(ModelUnavailableError):
                load_artifact("actual", root=Path(folder))

    def test_legacy_metadata_without_checksum_is_rejected_explicitly(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = [{"restaurant_id": 1, "local_date": date(2025, 1, 1) + timedelta(days=i),
                     "daily_booked_quantity": float(i % 5 + 1)} for i in range(70)]
            model_dir = Path(folder) / "demand" / "synthetic"
            save_artifact(train_and_evaluate(pd.DataFrame(rows)), "synthetic", root=Path(folder))
            import json
            metadata_path = model_dir / "metadata.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata.pop("artifact_sha256")
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            with self.assertRaisesRegex(ModelUnavailableError, "checksum"):
                load_artifact("synthetic", root=Path(folder))


if __name__ == "__main__":
    unittest.main()
