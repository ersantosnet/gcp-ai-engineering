#!/usr/bin/env python3
"""Runnable Demo & 2026 Multi-Option Trade-Off Planner for Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs.

Supports:
- `--plan` / `--dry-run` (default): Deterministic offline resource plan, 2026 GCP SKU cost estimate,
  and headless Matplotlib chart saved to `outputs/lesson_05_3_tradeoff.png`.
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

LESSON_ID = '05.3'
LESSON_TITLE = 'Multi-Model Co-Hosting (`DeploymentResourcePool`) vs'

OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "`DeploymentResourcePool` (Multi-Model Co-Hosting)",
        "sdk_abstraction": "aiplatform.DeploymentResourcePool.create() shared across many Endpoints",
        "latency_profile": "0 ms cold start (`~5–12ms` p99)",
        "cost_model": "Shared pool cost (~$7–$15/model/month when packing 20–50 models!)",
        "recommended_when": "Multi-tenant SaaS models, per-region/per-store tabular models (Scikit-Learn, XGBoost, LightGBM, small TF/ONNX)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 82.08
    },
    {
        "option_id": "OPT_2",
        "option_name": "Dedicated `Endpoint` per Model (Isolated VMs)",
        "sdk_abstraction": "1 DeployedModel = 1 Dedicated VM Pool",
        "latency_profile": "0 ms cold start",
        "cost_model": "$145–$900+/mo per model",
        "recommended_when": "High-QPS flagship models or heavy GPU models that saturate a full machine",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 82.08
    },
    {
        "option_id": "OPT_3",
        "option_name": "Google Cloud Run (Custom FastAPI + Model Container)",
        "sdk_abstraction": "Serverless Knative Container",
        "latency_profile": "0ms (warm) / 2–8s (cold start from 0)",
        "cost_model": "Pay-per-request-millisecond + CPU/RAM",
        "recommended_when": "Custom microservice APIs combining business logic, third-party APIs, and lightweight inference",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 14.2
    },
    {
        "option_id": "OPT_4",
        "option_name": "Google Kubernetes Engine (GKE + Triton Inference Server)",
        "sdk_abstraction": "Self-Managed K8s + NVIDIA Triton",
        "latency_profile": "0 ms cold start (`<3ms` dynamic batching)",
        "cost_model": "Cluster node commitment ($500–$5,000+/mo)",
        "recommended_when": "Mega-scale (>50,000 QPS) GPU fleet consolidation with dedicated Platform SRE teams",
        "relative_latency_score": 6.6,
        "relative_monthly_cost_usd": 6.16
    }
]

SDK_BLUEPRINT = '# Create a shared 2-node DeploymentResourcePool to co-host 25 regional XGBoost/Sklearn models\nshared_pool = aiplatform.DeploymentResourcePool.create(\n    deployment_resource_pool_id="regional-tabular-cohosting-pool-prod",\n    machine_type="n1-standard-8",\n    min_replica_count=2,\n    max_replica_count=8,\n    autoscaling_target_cpu_utilization=70,\n)'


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
