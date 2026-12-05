"""Fixed-location registry for trusted, locally trained forecasting artifacts."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import joblib

from app.ml.demand_forecasting import MODEL_VERSION
from app.ml.surplus_prediction import MODEL_VERSION as SURPLUS_MODEL_VERSION

DatasetSource = Literal["actual", "synthetic"]
ARTIFACT_ROOT = Path(__file__).resolve().parents[2] / "ml_artifacts"


class ModelUnavailableError(FileNotFoundError):
    """No model has been trained for this explicitly selected data source."""


def artifact_directory(source: DatasetSource, root: Path | None = None) -> Path:
    if source not in ("actual", "synthetic"):
        raise ValueError("source must be actual or synthetic")
    return (root or ARTIFACT_ROOT) / "demand" / source


def build_metadata(training: dict[str, Any], source: DatasetSource) -> dict[str, Any]:
    train = training["training_daily"]
    test = training["testing_daily"]
    return {
        "model_version": MODEL_VERSION,
        "model_type": training["model_type"],
        "training_timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset_source": source,
        "demonstration_only": source == "synthetic",
        "training_date_range": {"start": str(train.local_date.min()), "end": str(train.local_date.max())},
        "testing_date_range": {"start": str(test.local_date.min()), "end": str(test.local_date.max())},
        "training_sample_count": int(len(training["training_features"])),
        "testing_sample_count": int(training["test_scored_samples"]),
        "feature_names": list(training["feature_names"]),
        "comparison_metrics": training["comparison_metrics"],
        "selected_metrics": training["comparison_metrics"][training["model_type"]],
        "evaluation_scope": "Held-out observed restaurant-days only; missing booking dates were not treated as zero.",
        "forecast_semantics": "Observed booking quantities, including later cancellations and no-shows; not unconstrained demand.",
    }


def save_artifact(training: dict[str, Any], source: DatasetSource, root: Path | None = None) -> dict[str, Any]:
    directory = artifact_directory(source, root)
    directory.mkdir(parents=True, exist_ok=True)
    metadata = build_metadata(training, source)
    # Only fixed paths are ever loaded by this module. Callers cannot supply a
    # model path through an API request.
    joblib.dump(training["model"], directory / "model.joblib")
    metadata_path = directory / "metadata.json"
    temporary = metadata_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(metadata_path)
    return metadata


def load_artifact(source: DatasetSource, root: Path | None = None) -> tuple[Any, dict[str, Any]]:
    directory = artifact_directory(source, root)
    model_path = directory / "model.joblib"
    metadata_path = directory / "metadata.json"
    if not model_path.is_file() or not metadata_path.is_file():
        raise ModelUnavailableError(f"No {source} demand model is available; train it explicitly first")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("dataset_source") != source or metadata.get("model_version") != MODEL_VERSION:
        raise ModelUnavailableError("Demand model metadata is invalid or incompatible")
    model = joblib.load(model_path)
    return model, metadata


def save_surplus_artifact(training: dict[str, Any], source: DatasetSource, root: Path | None = None) -> dict[str, Any]:
    directory = (root or ARTIFACT_ROOT) / "surplus" / source
    directory.mkdir(parents=True, exist_ok=True)
    train, test = training["training_daily"], training["testing_daily"]
    metadata = {
        "model_version": SURPLUS_MODEL_VERSION, "model_type": training["model_type"],
        "training_timestamp": datetime.now(timezone.utc).isoformat(), "dataset_source": source,
        "demonstration_only": source == "synthetic",
        "training_date_range": {"start": str(train.local_date.min()), "end": str(train.local_date.max())},
        "testing_date_range": {"start": str(test.local_date.min()), "end": str(test.local_date.max())},
        "training_sample_count": int(len(training["training_features"])),
        "testing_sample_count": int(training["test_scored_samples"]),
        "feature_names": list(training["feature_names"]), "comparison_metrics": training["comparison_metrics"],
        "selected_metrics": training["comparison_metrics"][training["model_type"]],
        "evaluation_scope": "Recursive multi-day held-out forecast; prior predictions, never future actuals, feed later lag features.",
        "target_semantics": "Daily restaurant-level sum of new_quantity from initial_stock movements: listed surplus supply, not total food waste or unlisted surplus.",
    }
    joblib.dump(training["model"], directory / "model.joblib")
    tmp = directory / "metadata.json.tmp"
    tmp.write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(directory / "metadata.json")
    return metadata


def load_surplus_artifact(source: DatasetSource, root: Path | None = None) -> tuple[Any, dict[str, Any]]:
    if source not in ("actual", "synthetic"):
        raise ValueError("source must be actual or synthetic")
    directory = (root or ARTIFACT_ROOT) / "surplus" / source
    model_path, metadata_path = directory / "model.joblib", directory / "metadata.json"
    if not model_path.is_file() or not metadata_path.is_file():
        raise ModelUnavailableError(f"No {source} surplus model is available; train it explicitly first")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("dataset_source") != source or metadata.get("model_version") != SURPLUS_MODEL_VERSION:
        raise ModelUnavailableError("Surplus model metadata is invalid or incompatible")
    return joblib.load(model_path), metadata
