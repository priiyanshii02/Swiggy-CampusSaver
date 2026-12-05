"""Fixed-location registry for trusted, locally trained forecasting artifacts."""

from __future__ import annotations

import json
import hashlib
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


def inspect_artifact_status(kind: str, source: DatasetSource, root: Path | None = None) -> dict[str, Any]:
    """Inspect metadata and checksum without deserializing the model binary."""
    if kind not in {"demand", "surplus"}:
        raise ValueError("kind must be demand or surplus")
    if source not in ("actual", "synthetic"):
        raise ValueError("source must be actual or synthetic")
    directory = ((root or ARTIFACT_ROOT) / kind / source)
    model_path, metadata_path = directory / "model.joblib", directory / "metadata.json"
    if not model_path.is_file() or not metadata_path.is_file():
        return {"status": "missing", "dataset_source": source, "demonstration_only": source == "synthetic"}
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        expected_version = MODEL_VERSION if kind == "demand" else SURPLUS_MODEL_VERSION
        valid = (isinstance(metadata, dict) and metadata.get("dataset_source") == source
                 and metadata.get("model_version") == expected_version
                 and metadata.get("model_type") in {"historical_mean", "random_forest"}
                 and metadata.get("feature_names") == ["restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]
                 and isinstance(metadata.get("comparison_metrics"), dict)
                 and isinstance(metadata.get("validation_metrics"), dict)
                 and all(isinstance(metadata.get(key), dict) for key in ("training_date_range", "validation_date_range", "testing_date_range"))
                 and all(isinstance(metadata.get(key), int) and metadata[key] >= 0 for key in ("training_sample_count", "validation_sample_count", "testing_sample_count"))
                 and isinstance(metadata.get("evaluation_protocol"), str))
        checksum_valid = (isinstance(metadata, dict) and isinstance(metadata.get("artifact_sha256"), str)
                          and metadata["artifact_sha256"] == hashlib.sha256(model_path.read_bytes()).hexdigest())
    except (OSError, json.JSONDecodeError, TypeError, AttributeError):
        return {"status": "invalid", "dataset_source": source, "demonstration_only": source == "synthetic"}
    return {"status": "valid" if valid and checksum_valid else "invalid",
            "dataset_source": source, "demonstration_only": source == "synthetic",
            "metadata_valid": bool(valid), "checksum_valid": bool(checksum_valid),
            "model_version": metadata.get("model_version") if isinstance(metadata, dict) else None,
            "model_type": metadata.get("model_type") if isinstance(metadata, dict) else None}


def build_metadata(training: dict[str, Any], source: DatasetSource) -> dict[str, Any]:
    train = training["original_training_daily"]
    refit = training["training_daily"]
    test = training["testing_daily"]
    return {
        "model_version": MODEL_VERSION,
        "model_type": training["model_type"],
        "hyperparameters": {"n_estimators": 200, "min_samples_leaf": 2, "random_state": training.get("random_seed", 42), "training_n_jobs": -1, "prediction_n_jobs": 1} if training["model_type"] == "random_forest" else {"baseline": "restaurant-weekday mean with restaurant/global fallback"},
        "training_timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset_source": source,
        "demonstration_only": source == "synthetic",
        "training_date_range": {"start": str(train.local_date.min()), "end": str(train.local_date.max())},
        "refit_date_range": {"start": str(refit.local_date.min()), "end": str(refit.local_date.max())},
        "testing_date_range": {"start": str(test.local_date.min()), "end": str(test.local_date.max())},
        "training_sample_count": int(len(training["selection_training_features"])),
        "refit_sample_count": int(len(training["training_features"])),
        "testing_sample_count": int(training["test_scored_samples"]),
        "feature_names": list(training["feature_names"]),
        "validation_date_range": {"start": str(training["validation_daily"].local_date.min()), "end": str(training["validation_daily"].local_date.max())},
        "validation_metrics": training["validation_metrics"],
        "validation_sample_count": int(training["validation_metrics"][training["model_type"]]["scored_samples"]),
        "evaluation_protocol": training["evaluation_protocol"],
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
    model_path = directory / "model.joblib"
    joblib.dump(training["model"], model_path)
    metadata["artifact_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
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
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ModelUnavailableError("Demand model metadata is missing or corrupted") from exc
    if (not isinstance(metadata, dict) or metadata.get("dataset_source") != source
            or metadata.get("model_version") != MODEL_VERSION or metadata.get("model_type") not in {"historical_mean", "random_forest"}
            or metadata.get("feature_names") != ["restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]):
        raise ModelUnavailableError("Demand model metadata is invalid or incompatible")
    checksum = metadata.get("artifact_sha256")
    actual_checksum = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if not isinstance(checksum, str) or checksum != actual_checksum:
        raise ModelUnavailableError("Demand model artifact checksum is missing or invalid; retrain explicitly")
    model = joblib.load(model_path)
    return model, metadata


def save_surplus_artifact(training: dict[str, Any], source: DatasetSource, root: Path | None = None) -> dict[str, Any]:
    if source not in ("actual", "synthetic"):
        raise ValueError("source must be actual or synthetic")
    directory = (root or ARTIFACT_ROOT) / "surplus" / source
    directory.mkdir(parents=True, exist_ok=True)
    train, test = training["original_training_daily"], training["testing_daily"]
    refit = training["training_daily"]
    metadata = {
        "model_version": SURPLUS_MODEL_VERSION, "model_type": training["model_type"],
        "hyperparameters": {"n_estimators": 200, "min_samples_leaf": 2, "random_state": training.get("random_seed", 42), "training_n_jobs": -1, "prediction_n_jobs": 1} if training["model_type"] == "random_forest" else {"baseline": "restaurant-weekday mean with restaurant/global fallback"},
        "training_timestamp": datetime.now(timezone.utc).isoformat(), "dataset_source": source,
        "demonstration_only": source == "synthetic",
        "training_date_range": {"start": str(train.local_date.min()), "end": str(train.local_date.max())},
        "refit_date_range": {"start": str(refit.local_date.min()), "end": str(refit.local_date.max())},
        "testing_date_range": {"start": str(test.local_date.min()), "end": str(test.local_date.max())},
        "training_sample_count": int(len(training["selection_training_features"])),
        "refit_sample_count": int(len(training["training_features"])),
        "testing_sample_count": int(training["test_scored_samples"]),
        "feature_names": list(training["feature_names"]), "comparison_metrics": training["comparison_metrics"],
        "validation_date_range": {"start": str(training["validation_daily"].local_date.min()), "end": str(training["validation_daily"].local_date.max())},
        "validation_metrics": training["validation_metrics"],
        "validation_sample_count": int(training["validation_metrics"][training["model_type"]]["scored_samples"]),
        "evaluation_protocol": training["evaluation_protocol"],
        "selected_metrics": training["comparison_metrics"][training["model_type"]],
        "evaluation_scope": "Recursive multi-day held-out forecast; prior predictions, never future actuals, feed later lag features.",
        "target_semantics": "Daily restaurant-level sum of new_quantity from initial_stock movements: listed surplus supply, not total food waste or unlisted surplus.",
    }
    model_path = directory / "model.joblib"
    joblib.dump(training["model"], model_path)
    metadata["artifact_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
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
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ModelUnavailableError("Surplus model metadata is missing or corrupted") from exc
    if (not isinstance(metadata, dict) or metadata.get("dataset_source") != source
            or metadata.get("model_version") != SURPLUS_MODEL_VERSION or metadata.get("model_type") not in {"historical_mean", "random_forest"}
            or metadata.get("feature_names") != ["restaurant_id", "day_of_week", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]):
        raise ModelUnavailableError("Surplus model metadata is invalid or incompatible")
    if metadata.get("artifact_sha256") != hashlib.sha256(model_path.read_bytes()).hexdigest():
        raise ModelUnavailableError("Surplus model artifact checksum is missing or invalid; retrain explicitly")
    return joblib.load(model_path), metadata
