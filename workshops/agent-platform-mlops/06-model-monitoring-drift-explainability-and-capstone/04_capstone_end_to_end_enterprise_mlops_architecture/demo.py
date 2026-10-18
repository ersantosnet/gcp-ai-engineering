#!/usr/bin/env python3
"""Runnable Demo & 2026 Multi-Option Trade-Off Planner for Lesson 06.4: Enterprise Capstone — End-to-End Multi-Service MLOps System on Gemini Enterprise Agent Platform.

Supports:
- `--plan` / `--dry-run` (default): Deterministic offline resource plan, 2026 GCP SKU cost estimate,
  and headless Matplotlib chart saved to `outputs/lesson_06_4_tradeoff.png`.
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

LESSON_ID = '06.4'
LESSON_TITLE = 'Enterprise Capstone — End-to-End Multi-Service MLOps System on Gemini Enterprise Agent Platform'

OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "Data & Feature Layer Choice: BigQuery-Native `FeatureGroup` + `FeatureOnlineStore` (Optimized `<2ms`) + `In-Container CPR`",
        "sdk_abstraction": "Zero-copy BQ + <2ms online scalar & embedding lookup",
        "latency_profile": "`1.8 ms` p99 feature + vector fetch",
        "cost_model": "$320/mo base",
        "recommended_when": "Selected for the Capstone Real-Time Fraud & Personalization Engine",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 244.8
    },
    {
        "option_id": "OPT_2",
        "option_name": "Vector & Semantic Retrieval Layer Choice: Agent Retrieval (`Vector Search 2.0`) `Collection` with Hybrid RRF + `VertexRanker`",
        "sdk_abstraction": "Unified DataObject payload + Dense/Sparse RRF",
        "latency_profile": "`8.5 ms` p99 hybrid retrieval",
        "cost_model": "Serverless pay-per-query",
        "recommended_when": "Selected for the Capstone Merchant Dispute & Policy Context Engine",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 462.24
    },
    {
        "option_id": "OPT_3",
        "option_name": "Training, HPO & Orchestration Choice: KFP v2 `PipelineJob` + `PersistentResource` + Vizier Multi-Objective Study",
        "sdk_abstraction": "Cached KFP DAG + Bayesian Pareto tuning (AUC vs Latency)",
        "latency_profile": "0s warm start on `PersistentResource`",
        "cost_model": "$0.03/pipeline + Spot/Warm compute",
        "recommended_when": "Selected for the Capstone Continuous Training (`CT`) Pipeline",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 656.64
    },
    {
        "option_id": "OPT_4",
        "option_name": "Serving & Monitoring Choice: `DeploymentResourcePool` (Co-Hosting 15 Regional Models) + Skew/Drift/Shapley Monitoring",
        "sdk_abstraction": "Shared 2-node co-hosting pool + 6-hour JSD & Shapley monitor",
        "latency_profile": "`0 ms` cold start, `4.2 ms` inference",
        "cost_model": "$290/mo total across all 15 models (vs $2,175/mo on dedicated endpoints!)",
        "recommended_when": "Selected for the Capstone Serving & Closed-Loop Governance Layer",
        "relative_latency_score": 6.6,
        "relative_monthly_cost_usd": 61.98
    }
]

SDK_BLUEPRINT = 'capstone_blueprint = {\n    "feature_layer": "FeatureOnlineStore(Optimized) + FeatureGroup(BigQuery Zero-Copy)",\n    "vector_layer": "Agent Retrieval (Vector Search 2.0 Collection + Hybrid RRF + VertexRanker)",\n    "training_and_hpo": "CustomTrainingJob on PersistentResource + Vizier Multi-Objective StudySpec",\n    "orchestration": "Agent Platform Pipelines (KFP v2 @dsl.pipeline with enable_caching=True)",\n    "serving_layer": "DeploymentResourcePool (15 Co-Hosted Regional Models) + Canary TrafficSplit",\n    "monitoring_and_xai": "ModelDeploymentMonitoringJob (Skew JSD<=0.15, Drift JSD<=0.20, Sampled Shapley)",\n}'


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
