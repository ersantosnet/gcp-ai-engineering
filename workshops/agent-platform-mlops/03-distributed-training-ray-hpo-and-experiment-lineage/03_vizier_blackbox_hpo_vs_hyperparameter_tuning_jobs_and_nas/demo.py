#!/usr/bin/env python3
"""Runnable Demo & 2026 Multi-Option Trade-Off Planner for Lesson 03.3: Hyperparameter & Architecture Optimization — Agent Platform Vizier vs.

Supports:
- `--plan` / `--dry-run` (default): Deterministic offline resource plan, 2026 GCP SKU cost estimate,
  and headless Matplotlib chart saved to `outputs/lesson_03_3_tradeoff.png`.
- `--live --yes-i-accept-costs`: Real `google.cloud.aiplatform` SDK initialization & resource verification
  guarded by `mlops_lab.cost_guard` and `mlops_lab.preflight`.
- `--teardown`: Removes any lesson resources recorded in `.mlops_lab_state.json`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import pandas as pd

_MLOPS_ROOT = Path(__file__).resolve().parents[2]
if str(_MLOPS_ROOT) not in sys.path:
    sys.path.insert(0, str(_MLOPS_ROOT))

from mlops_lab import (
    build_resource_labels,
    estimate_live_run_cost_usd,
    execute_live_sdk_verification,
    load_preflight_config,
    normalize_options_pricing,
    save_tradeoff_chart,
    teardown_lesson_resources,
)

LESSON_ID = '03.3'
LESSON_TITLE = 'Hyperparameter & Architecture Optimization — Agent Platform Vizier vs'

OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Platform Vizier (`StudySpec` Ask-and-Tell API)",
        "sdk_abstraction": "VizierServiceClient (SuggestTrials / CompleteTrial)",
        "latency_profile": "Milliseconds per Bayesian suggestion",
        "cost_model": "Free tier for standard studies / per-trial fee for advanced algorithms",
        "recommended_when": "Multi-objective optimization, tuning non-CustomJob targets (Ray, BQML, prompt/RAG weights, pricing rules)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 40.0
    },
    {
        "option_id": "OPT_2",
        "option_name": "Managed `HyperparameterTuningJob`",
        "sdk_abstraction": "aiplatform.HyperparameterTuningJob",
        "latency_profile": "Spins up `max_parallel_trial_count` `CustomJob` containers",
        "cost_model": "Pay only for the underlying `CustomJob` trial VMs",
        "recommended_when": "Standard parallel hyperparameter tuning of containerized PyTorch/XGBoost/Sklearn training scripts",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 40.0
    },
    {
        "option_id": "OPT_3",
        "option_name": "Neural Architecture Search (`NasJob` + `PyGlove`)",
        "sdk_abstraction": "aiplatform.NasJob + pyglove symbolic search spaces",
        "latency_profile": "Multi-trial reinforcement/evolutionary controller",
        "cost_model": "Trial compute + NAS controller",
        "recommended_when": "Designing custom hardware-aware Vision, Audio, or Edge neural network backbones",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 14.2
    }
]

SDK_BLUEPRINT = '# Multi-Objective Vizier StudySpec: Maximize ROC-AUC while Minimizing Inference Latency (ms)\nvizier_study_spec = {\n    "metrics": [\n        {"metric_id": "roc_auc", "goal": "MAXIMIZE"},\n        {"metric_id": "p99_latency_ms", "goal": "MINIMIZE", "safety_config": {"safety_threshold": 10.0}},\n    ],\n    "parameters": [\n        {"parameter_id": "learning_rate", "double_value_spec": {"min_value": 1e-4, "max_value": 0.3}, "scale_type": "UNIT_LOG_SCALE"},\n        {"parameter_id": "max_depth", "integer_value_spec": {"min_value": 3, "max_value": 12}},\n    ],\n    "algorithm": "ALGORITHM_UNSPECIFIED",  # Defaults to Google Vizier Bayesian Gaussian Process Bandit\n    "automated_stopping_spec": {"median_automated_stopping_spec": {"use_elapsed_duration": True}},\n}'


def run_demo(
    live: bool = False,
    yes_i_accept_costs: bool = False,
    project: str | None = None,
    location: str | None = None,
) -> pd.DataFrame:
    config = load_preflight_config(project_override=project, location_override=location)
    labels = build_resource_labels(LESSON_ID, component="demo")
    run_est = estimate_live_run_cost_usd(LESSON_ID)

    print("=" * 88)
    print(f"Lesson {LESSON_ID}: {LESSON_TITLE}")
    print(f"Mode: {'LIVE GCP SDK (--live --yes-i-accept-costs)' if live else 'OFFLINE PLAN & 2026 FINOPS SIMULATION (--plan)'}")
    print(f"Resource Labels: {labels} | Single-Run Estimate: ${run_est['estimated_single_run_usd']:.2f} USD")
    print("=" * 88)

    if live:
        execute_live_sdk_verification(LESSON_ID, config=config, yes_i_accept_costs=yes_i_accept_costs)

    normalized_options = normalize_options_pricing(OPTIONS_DATA)
    df = pd.DataFrame(normalized_options)
    print("\n[1/3] Multi-Option Architectural Trade-Off & 2026 GCP Pricing Matrix:")
    print(
        df[["option_id", "option_name", "latency_profile", "relative_monthly_cost_usd", "cost_model"]].to_string(
            index=False
        )
    )

    print("\n[2/3] Production Gemini Enterprise Agent Platform SDK Blueprint:")
    print(SDK_BLUEPRINT)

    chart_path = save_tradeoff_chart(df, LESSON_ID, LESSON_TITLE, __file__)
    best_row = df.iloc[0]
    print(f"\n[3/3] Saved Trade-Off Visualization: {chart_path.relative_to(Path(__file__).resolve().parent)}")
    print(f"      Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=f"Lesson {LESSON_ID}: {LESSON_TITLE}")
    parser.add_argument("--plan", action="store_true", default=True, help="Run offline resource & cost planner (default)")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Alias for --plan")
    parser.add_argument("--live", action="store_true", help="Execute live against Google Cloud Vertex AI / Agent Platform")
    parser.add_argument(
        "--yes-i-accept-costs",
        action="store_true",
        help="Confirm cloud billing when running with --live",
    )
    parser.add_argument("--teardown", action="store_true", help="Tear down resources recorded for this lesson")
    parser.add_argument("--project", type=str, default=None, help="Override GOOGLE_CLOUD_PROJECT")
    parser.add_argument("--location", type=str, default=None, help="Override GOOGLE_CLOUD_LOCATION")
    args = parser.parse_args()

    if args.teardown:
        teardown_lesson_resources(LESSON_ID, live=args.live)
        return

    df = run_demo(
        live=args.live,
        yes_i_accept_costs=args.yes_i_accept_costs,
        project=args.project,
        location=args.location,
    )
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
