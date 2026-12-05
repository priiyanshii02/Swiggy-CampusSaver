"""Run reproducible, source-separated Phase 3 model evaluation."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from time import perf_counter

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ml.dataset_audit import audit_dataset
from app.ml.ranking_metrics import ndcg_at_k, precision_at_k, recall_at_k
from scripts.generate_synthetic_data import generate


def _metrics(result: dict) -> dict:
    return {name: {key: (float(value) if hasattr(value, "item") else value) for key, value in metrics.items()}
            for name, metrics in result["comparison_metrics"].items()}


def render_markdown(report: dict) -> str:
    lines = ["# Phase 3 Module 9 Evaluation", "", f"- Dataset source: **{report.get('dataset_source', 'unknown')}**",
             f"- Demonstration only: **{report.get('demonstration_only', 'unknown')}**",
             f"- Evaluation timestamp: {report.get('evaluation_timestamp', 'unavailable')}",
             f"- Seed: {report.get('seed', 'unavailable')}", "",
             "## Dataset quality", "", "| Dataset | Status | Rows | Restaurants | Date range | Missing calendar dates |",
             "|---|---:|---:|---:|---|---:|"]
    for name, audit in report.get("datasets", {}).items():
        coverage = audit.get("date_coverage", {})
        lines.append(f"| {name} | {audit.get('status')} | {audit.get('row_count')} | {audit.get('restaurant_coverage', {}).get('count')} | {coverage.get('start')} to {coverage.get('end')} | {coverage.get('missing_calendar_dates')} |")
    lines.extend(["", "## Forecast evaluation", "", "Protocol: " + str(report.get("methodology", "unavailable")), ""])
    for name in ("demand", "surplus"):
        section = report.get(name, {})
        lines.extend([f"### {name.title()}", ""])
        if section.get("status") != "measured":
            lines.append(f"Status: **{section.get('status', 'unavailable')}**. {section.get('detail', '')}")
            lines.append("")
            continue
        lines.append(f"Selected model: **{section.get('selected_model')}**. {section.get('selection_rationale')}")
        lines.append("")
        lines.extend(["| Model | MAE | RMSE | R-squared | Samples | Baseline improvement |",
                      "|---|---:|---:|---:|---:|---:|"])
        for model_name, metrics in section.get("final_test_metrics", {}).items():
            lines.append(f"| {model_name} | {metrics.get('mae')} | {metrics.get('rmse')} | {metrics.get('r2')} | {metrics.get('scored_samples')} | {metrics.get('baseline_improvement_percent')}% |")
        lines.extend(["", "Per-restaurant test metrics:", "", "| Restaurant | Status | MAE | RMSE | R-squared | Samples | Baseline improvement | Coverage |",
                      "|---:|---|---:|---:|---:|---:|---:|---:|"])
        for restaurant_id, metrics in section.get("per_restaurant_metrics", {}).items():
            lines.append(f"| {restaurant_id} | {metrics.get('status', 'measured')} | {metrics.get('mae')} | {metrics.get('rmse')} | {metrics.get('r2')} | {metrics.get('scored_samples')} | {metrics.get('baseline_improvement_percent')}% | {metrics.get('forecast_coverage')} |")
        lines.extend(["", "Recursive rolling-origin horizon metrics:", "", "| Horizon | Status | Origins | Samples | Coverage | Selected model MAE | RMSE | R-squared |",
                      "|---:|---|---:|---:|---:|---:|---:|---:|"])
        for horizon, metrics in section.get("forecast_horizons", {}).items():
            selected = metrics.get("selected_model", {})
            lines.append(f"| {horizon} | {metrics.get('status')} | {metrics.get('origin_count', 0)} | {metrics.get('sample_count', 0)} | {metrics.get('forecast_coverage')} | {selected.get('mae')} | {selected.get('rmse')} | {selected.get('r2')} |")
        lines.append("")
    lines.extend(["## Other evaluation", "", f"- Recommendation fixture metrics: `{json.dumps(report.get('recommendation_ranking', {}), sort_keys=True)}`",
                  f"- Pricing: {report.get('pricing')}", f"- Analytics consistency: {report.get('analytics_consistency')}",
                  f"- Artifact integrity: `{json.dumps(report.get('artifact_integrity', {}), sort_keys=True)}`", "",
                  "## Limitations", ""])
    lines.extend(f"- {item}" for item in report.get("known_limitations", []))
    lines.extend(["", f"Total evaluation runtime: {report.get('total_evaluation_runtime_seconds', report.get('total_command_runtime_seconds', 'unavailable'))} seconds.", ""])
    return "\n".join(lines)


def run(source: str, seed: int) -> dict:
    from app.ml.model_registry import inspect_artifact_status
    from app.ml.demand_forecasting import InsufficientDemandHistory, normalize_daily_dataset as normalize_demand, train_and_evaluate as evaluate_demand
    from app.ml.surplus_prediction import InsufficientSurplusHistory, normalize_daily_dataset as normalize_surplus, train_and_evaluate as evaluate_surplus
    evaluation_started = perf_counter()
    timings = {}
    load_started = perf_counter()
    print(f"[{source}] loading datasets", flush=True)
    if source == "synthetic":
        data_dir = ROOT / "datasets" / "synthetic"
        demand_path, surplus_path = data_dir / "synthetic_demand.csv", data_dir / "synthetic_surplus.csv"
        if not demand_path.exists() or not surplus_path.exists():
            generate(data_dir, rows=1000, seed=seed)
        raw_demand, raw_surplus = pd.read_csv(demand_path), pd.read_csv(surplus_path)
        for name, frame in (("demand", raw_demand), ("surplus", raw_surplus)):
            if "synthetic" not in frame or not frame.synthetic.fillna(False).astype(bool).all():
                raise ValueError(f"{name} source file is not explicitly labeled synthetic")
    else:
        from app.ml.data_loader import extract_ml_data
        from app.ml.demand_forecasting import prepare_restaurant_demand_dataset
        from app.ml.surplus_prediction import prepare_restaurant_surplus_dataset
        tables = extract_ml_data()
        raw_demand, raw_surplus = prepare_restaurant_demand_dataset(tables), prepare_restaurant_surplus_dataset(tables)
    print(f"[{source}] dataset loading complete in {perf_counter() - load_started:.2f}s", flush=True)
    timings["dataset_loading_seconds"] = round(perf_counter() - load_started, 4)
    demand = normalize_demand(raw_demand)
    surplus = normalize_surplus(raw_surplus)
    audit_started = perf_counter()
    print(f"[{source}] auditing datasets", flush=True)
    demand_audit = audit_dataset(demand, kind="demand", source=source)
    surplus_audit = audit_dataset(surplus, kind="surplus", source=source)
    demand_audit["source_record_count_before_daily_aggregation"] = len(raw_demand)
    surplus_audit["source_record_count_before_daily_aggregation"] = len(raw_surplus)
    print(f"[{source}] dataset audit complete in {perf_counter() - audit_started:.2f}s", flush=True)
    timings["dataset_audit_seconds"] = round(perf_counter() - audit_started, 4)
    report = {"project": "Swiggy CampusSaver", "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset_source": source, "demonstration_only": source == "synthetic", "seed": seed,
        "methodology": "70/15/15 chronological calendar-date split. Validation MAE selects; refit on training+validation; recursive final test is evaluated once.",
        "datasets": {"demand": demand_audit, "surplus": surplus_audit},
        "leakage_audit": {"demand": "Target is recorded booking quantity, including later cancellations/no-shows; absent dates are not zero. Lag features use preceding observed rows per restaurant.",
            "surplus": "Target comes only from initial_stock movement new_quantity; booking reservations, cancellations and manual adjustments are excluded. Lags require seven prior calendar dates per restaurant.",
            "automated_checks": "Features are built by restaurant independently and from prior observations only; final testing dates do not participate in selection."},
        "forecast_horizons": {},
        "recommendation_ranking": {"status": "controlled_fixture_only", "real_world_quality": "unavailable",
            "fixture": {"precision_at_3": precision_at_k(["a", "b", "c"], {"a", "c"}, 3),
                "recall_at_3": recall_at_k(["a", "b", "c"], {"a", "c"}, 3),
                "ndcg_at_3": ndcg_at_k(["a", "b", "c"], {"a": 1, "c": 1}, 3)}},
        "pricing": {"status": "rule_based", "accuracy_metrics": "not_applicable", "verification": "unittest suite is executed separately from this evaluation command"},
        "analytics_consistency": {"status": "operational_calculations", "verification": "unittest suite is executed separately from this evaluation command"},
        "automated_tests": {"status": "not_run_by_evaluation_command", "test_count": None,
            "command": "python -m unittest discover -s tests -v"},
        "manual_verification": {"status": "not_performed_by_evaluation_command"},
        "artifact_integrity": {source_name: {kind: inspect_artifact_status(kind, source_name)
            for kind in ("demand", "surplus")} for source_name in ("actual", "synthetic")},
        "known_limitations": ["Recorded bookings are not unconstrained demand.", "Missing restaurant-date records are unknown.",
            "Synthetic results are demonstration-only.", "Historical recommendation relevance labels are unavailable."],
        "recommendations": ["Collect longer, representative actual histories with reliable listing exposure.",
            "Capture point-in-time supply and price snapshots before adding those as features."]}
    for key, data, evaluator, error_type in (("demand", demand, evaluate_demand, InsufficientDemandHistory),
                                              ("surplus", surplus, evaluate_surplus, InsufficientSurplusHistory)):
        try:
            print(f"[{source}] {key} evaluation starting", flush=True)
            timings[key] = {}
            def callback(stage, elapsed, model_name=key):
                timings[model_name][f"{stage}_elapsed_seconds"] = round(elapsed, 4)
                print(f"[{source}] {model_name} {stage} complete; elapsed {elapsed:.2f}s", flush=True)
            result = evaluator(data, random_seed=seed, progress=callback)
            measured = _metrics(result)
            baseline_mae = measured["historical_mean"]["mae"]
            for model_metrics in measured.values():
                mae = model_metrics["mae"]
                model_metrics["baseline_improvement_percent"] = (
                    (baseline_mae - mae) / baseline_mae * 100.0 if baseline_mae not in (None, 0) and mae is not None
                    else (0.0 if baseline_mae == 0 and mae == 0 else None)
                )
            report[key] = {"status": "measured", "selected_model": result["model_type"],
                "validation_metrics": result["validation_metrics"], "final_test_metrics": measured,
                "training_samples": len(result["selection_training_features"]), "refit_training_samples": len(result["training_features"]),
                "validation_dates": [str(result["validation_daily"].local_date.min()), str(result["validation_daily"].local_date.max())],
                "testing_dates": [str(result["testing_daily"].local_date.min()), str(result["testing_daily"].local_date.max())],
                "forecast_coverage": {name: metrics["scored_samples"] / max(1, len(result["testing_daily"])) for name, metrics in result["comparison_metrics"].items()},
                "features": result["feature_names"], "protocol": result["evaluation_protocol"], "random_seed": seed}
            report[key]["model_version"] = "demand-forecast-v1" if key == "demand" else "surplus-forecast-v1"
            report[key]["per_restaurant_metrics"] = result["per_restaurant_metrics"]
            report[key]["forecast_horizons"] = result["forecast_horizons"]
            report[key]["selection_rationale"] = "Selected by lower validation MAE; historical mean wins ties. Final-test metrics do not select the model."
            report["forecast_horizons"][key] = result["forecast_horizons"]
        except error_type as exc:
            report[key] = {"status": "insufficient_data", "detail": str(exc), "final_test_metrics": None}
            report["forecast_horizons"][key] = {f"{h}_day": {"status": "unavailable", "reason": str(exc), "sample_count": 0, "origin_count": 0}
                for h in (1, 7, 14, 30)}
    report["timings"] = timings
    report["total_evaluation_runtime_seconds"] = round(perf_counter() - evaluation_started, 4)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("actual", "synthetic"), required=True)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    evaluation_started = perf_counter()
    output = ROOT / "evaluation_reports" / args.source
    output.mkdir(parents=True, exist_ok=True)
    json_path, markdown_path = output / "evaluation.json", output / "evaluation.md"
    running_report = {"project": "Swiggy CampusSaver", "dataset_source": args.source, "status": "running"}
    json_path.write_text(json.dumps(running_report, indent=2), encoding="utf-8")
    markdown_path.write_text(render_markdown(running_report), encoding="utf-8")
    try:
        report = run(args.source, args.seed)
    except KeyboardInterrupt:
        report = {"project": "Swiggy CampusSaver", "dataset_source": args.source, "status": "interrupted",
                  "detail": "Evaluation was interrupted before a completed report was produced."}
        print(f"[{args.source}] evaluation interrupted", flush=True)
        return_code = 130
    except Exception as exc:
        report = {"project": "Swiggy CampusSaver", "dataset_source": args.source, "status": "evaluation_failed", "detail": f"{type(exc).__name__}: {exc}"}
        print(f"[{args.source}] evaluation failed: {type(exc).__name__}: {exc}", flush=True)
        return_code = 2
    else:
        return_code = 0
    report["total_command_runtime_seconds"] = round(perf_counter() - evaluation_started, 4)
    print(f"[{args.source}] report generation starting", flush=True)
    json_path.write_text(json.dumps(report, indent=2, default=str, allow_nan=False), encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    print(f"[{args.source}] report generation complete", flush=True)
    print(json.dumps({"status": report.get("status", "complete"), "json_report": str(json_path.relative_to(ROOT)),
                      "markdown_report": str(markdown_path.relative_to(ROOT)), "dataset_source": args.source}, indent=2))
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
