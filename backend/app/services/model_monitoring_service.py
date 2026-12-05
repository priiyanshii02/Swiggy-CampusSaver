"""Safe read-only monitoring of model metadata and configured heuristics."""
from __future__ import annotations

import json
from datetime import date, datetime
from math import isfinite
from pathlib import Path
from typing import Any

from app.ml.demand_forecasting import FEATURE_NAMES as DEMAND_FEATURES, MODEL_VERSION as DEMAND_VERSION
from app.ml.dynamic_pricing import DEFAULT_POLICY
from app.ml.event_restaurant_matching import DEFAULT_WEIGHTS as EVENT_MATCH_WEIGHTS
from app.ml.model_registry import ARTIFACT_ROOT, artifact_directory
from app.ml.student_recommendation import DEFAULT_WEIGHTS as STUDENT_REC_WEIGHTS
from app.ml.surplus_prediction import FEATURE_NAMES as SURPLUS_FEATURES, MODEL_VERSION as SURPLUS_VERSION
from app.services.pickup_schedule import LOCAL_TZ

DEMAND_EVALUATION_SCOPE = "Held-out observed restaurant-days only; missing booking dates were not treated as zero."
DEMAND_SEMANTICS = "Observed booking quantities, including later cancellations and no-shows; not unconstrained demand."
SURPLUS_EVALUATION_SCOPE = "Recursive multi-day held-out forecast; prior predictions, never future actuals, feed later lag features."
SURPLUS_SEMANTICS = "Daily restaurant-level sum of new_quantity from initial_stock movements: listed surplus supply, not total food waste or unlisted surplus."


def _finite_metric(value: Any, *, nonnegative: bool = False):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("metric must be numeric or null")
    result = float(value)
    if not isfinite(result) or (nonnegative and result < 0):
        raise ValueError("metric is outside its valid range")
    return result


def _validate_metadata(metadata: Any, *, source: str, expected_version: str, expected_features: list[str],
                       expected_scope: str, expected_semantics: str):
    if not isinstance(metadata, dict):
        raise ValueError("metadata root must be an object")
    if metadata.get("dataset_source") != source:
        raise ValueError("metadata source does not match its registry directory")
    if metadata.get("demonstration_only") is not (source == "synthetic"):
        raise ValueError("demonstration label is inconsistent with the registry source")
    if metadata.get("model_version") != expected_version:
        raise ValueError("model version is invalid or incompatible")
    if metadata.get("model_type") not in {"historical_mean", "random_forest"}:
        raise ValueError("model type is invalid")
    timestamp = metadata.get("training_timestamp")
    if not isinstance(timestamp, str):
        raise ValueError("training timestamp is unavailable")
    parsed_timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if parsed_timestamp.tzinfo is None or parsed_timestamp.utcoffset() is None:
        raise ValueError("training timestamp must include a timezone")
    ranges = {}
    for key, output_key in (("training_date_range", "training_date_range"), ("testing_date_range", "evaluation_date_range")):
        value = metadata.get(key)
        if not isinstance(value, dict):
            raise ValueError(f"{key} must be an object")
        start, end = date.fromisoformat(str(value.get("start"))), date.fromisoformat(str(value.get("end")))
        if start > end:
            raise ValueError(f"{key} is reversed")
        ranges[output_key] = {"start": start.isoformat(), "end": end.isoformat()}
    if date.fromisoformat(ranges["training_date_range"]["end"]) >= date.fromisoformat(
        ranges["evaluation_date_range"]["start"]
    ):
        raise ValueError("training and evaluation date ranges overlap or are out of order")
    training_count = metadata.get("training_sample_count")
    evaluation_count = metadata.get("testing_sample_count")
    if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in (training_count, evaluation_count)):
        raise ValueError("sample counts must be nonnegative integers")
    features = metadata.get("feature_names")
    if not isinstance(features, list) or not all(isinstance(item, str) for item in features):
        raise ValueError("feature names are invalid")
    comparisons = metadata.get("comparison_metrics")
    selected_type = metadata["model_type"]
    if not isinstance(comparisons, dict) or selected_type not in comparisons or "historical_mean" not in comparisons:
        raise ValueError("comparison and baseline metrics are required")
    sanitized_comparisons = {}
    for name, metrics in comparisons.items():
        if not isinstance(name, str) or not isinstance(metrics, dict):
            raise ValueError("comparison metrics are malformed")
        sanitized_comparisons[name] = {
            "mae": _finite_metric(metrics.get("mae"), nonnegative=True),
            "rmse": _finite_metric(metrics.get("rmse"), nonnegative=True),
            "r2": _finite_metric(metrics.get("r2")),
            "scored_samples": metrics.get("scored_samples"),
        }
        count = sanitized_comparisons[name]["scored_samples"]
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("scored sample count must be a nonnegative integer")
        if count != evaluation_count:
            raise ValueError("scored sample count disagrees with the evaluation sample count")
    selected = metadata.get("selected_metrics")
    if not isinstance(selected, dict):
        raise ValueError("selected metrics are missing")
    sanitized_selected = {
        "mae": _finite_metric(selected.get("mae"), nonnegative=True),
        "rmse": _finite_metric(selected.get("rmse"), nonnegative=True),
        "r2": _finite_metric(selected.get("r2")),
        "scored_samples": selected.get("scored_samples"),
    }
    if sanitized_selected != sanitized_comparisons[selected_type]:
        raise ValueError("selected metrics disagree with the model comparison")
    if metadata.get("feature_names") != expected_features:
        raise ValueError("feature names do not match this model version")
    if metadata.get("evaluation_scope") != expected_scope:
        raise ValueError("evaluation scope is invalid or incompatible")
    semantics = metadata.get("forecast_semantics", metadata.get("target_semantics"))
    if semantics != expected_semantics:
        raise ValueError("target semantics are invalid or incompatible")
    return {
        "model_version": expected_version,
        "model_type": selected_type,
        "training_timestamp": parsed_timestamp,
        "dataset_source": source,
        "demonstration_only": source == "synthetic",
        **ranges,
        "training_sample_count": training_count,
        "evaluation_sample_count": evaluation_count,
        "feature_names": expected_features,
        "baseline_metrics": sanitized_comparisons["historical_mean"],
        "baseline_model_type": "historical_mean",
        "comparison_metrics": sanitized_comparisons,
        "selected_metrics": sanitized_selected,
        "evaluation_scope": expected_scope,
        "target_semantics": expected_semantics,
    }


def _forecast_model(name: str, family: str, source: str, root: Path | None,
                    version: str, features: list[str]):
    directory = artifact_directory(source, root=root) if family == "demand" else (root or ARTIFACT_ROOT) / "surplus" / source
    model_path = directory / "model.joblib"
    metadata_path = directory / "metadata.json"
    metadata_exists = metadata_path.is_file()
    artifact_exists = model_path.is_file()
    base = {
        "model_name": name,
        "model_version": version,
        "model_type": None,
        "dataset_source": source,
        "artifact_available": artifact_exists,
        "metadata_available": metadata_exists,
        "metadata_valid": False,
        "metadata_status": "missing" if not metadata_exists else "invalid",
        "artifact_integrity_checked": False,
        "serialized_artifact_deserialized": False,
        "demonstration_only": source == "synthetic",
        "availability_status": "artifact_missing" if not artifact_exists else "metadata_missing" if not metadata_exists else "metadata_invalid",
        "operational_readiness": "demonstration_only" if source == "synthetic" else "unavailable",
        "training_timestamp": None,
        "training_date_range": None,
        "evaluation_date_range": None,
        "training_sample_count": None,
        "evaluation_sample_count": None,
        "baseline_metrics": None,
        "baseline_model_type": "historical_mean",
        "comparison_metrics": None,
        "selected_metrics": None,
        "feature_names": features,
        "evaluation_scope": None,
        "target_semantics": None,
        "limitations": ["Model artifact availability does not certify operational quality."],
    }
    if not metadata_exists:
        return base
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        is_demand = family == "demand"
        validated = _validate_metadata(metadata, source=source, expected_version=version, expected_features=features,
            expected_scope=DEMAND_EVALUATION_SCOPE if is_demand else SURPLUS_EVALUATION_SCOPE,
            expected_semantics=DEMAND_SEMANTICS if is_demand else SURPLUS_SEMANTICS)
    except (OSError, json.JSONDecodeError, TypeError, ValueError, OverflowError):
        base["availability_status"] = "metadata_invalid" if metadata_exists else "artifact_missing"
        return base
    base.update(validated)
    base["metadata_valid"] = True
    base["metadata_status"] = "valid"
    base["availability_status"] = "available" if artifact_exists else "artifact_missing"
    base["operational_readiness"] = (
        "demonstration_only" if source == "synthetic" else "metadata_valid_artifact_present_not_deserialized" if artifact_exists else "unavailable"
    )
    if source == "synthetic":
        base["limitations"].append("Synthetic evaluation metrics are demonstration-only and are not real-world accuracy.")
    return base


def _algorithm(name: str, algorithm_type: str, configuration: dict[str, Any], limitations: list[str]):
    return {
        "model_name": name,
        "model_version": None,
        "model_type": algorithm_type,
        "dataset_source": "operational_records_or_request_inputs",
        "artifact_available": False,
        "metadata_available": True,
        "demonstration_only": False,
        "availability_status": "algorithm_available",
        "operational_readiness": "configured",
        "training_timestamp": None,
        "training_date_range": None,
        "evaluation_date_range": None,
        "training_sample_count": None,
        "evaluation_sample_count": None,
        "baseline_metrics": None,
        "baseline_model_type": None,
        "comparison_metrics": None,
        "selected_metrics": None,
        "feature_names": None,
        "evaluation_scope": "No trained model evaluation is defined for this algorithm.",
        "target_semantics": None,
        "configuration": configuration,
        "limitations": limitations,
    }


def get_model_monitoring(*, root: Path | None = None) -> dict[str, Any]:
    models = []
    for source in ("actual", "synthetic"):
        models.append(_forecast_model("demand_forecasting", "demand", source, root, DEMAND_VERSION, list(DEMAND_FEATURES)))
        models.append(_forecast_model("surplus_quantity_prediction", "surplus", source, root, SURPLUS_VERSION, list(SURPLUS_FEATURES)))
    models.extend([
        _algorithm("dynamic_pricing", "rule_based_pricing",
            {"time_bands_minutes_to_close_and_discount_percent": DEFAULT_POLICY.time_bands,
             "inventory_bands_quantity_and_discount_percent": DEFAULT_POLICY.inventory_bands,
             "maximum_combined_discount_percent": str(DEFAULT_POLICY.max_combined_discount_percent),
             "price_floor_percent_of_regular_price": str(DEFAULT_POLICY.price_floor_percent),
             "forecast_adjustments_enabled": DEFAULT_POLICY.forecast_adjustments_enabled},
            ["Recommendations are advisory and do not update listing prices.", "No trained accuracy metrics apply."]),
        _algorithm("student_recommendations", "content_based_weighted_heuristic",
            {"component_weights": STUDENT_REC_WEIGHTS, "minimum_personalized_bookings": 2,
             "candidate_limit": 500, "cold_start_strategy": "non-personalized fallback ranking"},
            ["Cold-start users receive non-personalized ranking.", "Scores are ranking values, not probabilities."]),
        _algorithm("event_restaurant_matching", "evidence_weighted_heuristic",
            {"component_weights": EVENT_MATCH_WEIGHTS, "candidate_limit": 300,
             "minimum_completed_orders_for_performance_evidence": 3},
            ["Matches are advisory and do not guarantee capacity, affordability, delivery, or dietary compliance."]),
    ])
    return {
        "generated_at": datetime.now(LOCAL_TZ),
        "artifact_policy": "Demand and surplus actual/synthetic sources are reported separately. Metadata is validated from fixed registry paths without loading serialized artifacts. Synthetic artifacts are demonstration-only.",
        "training_performed": False,
        "models": models,
    }
