#!/usr/bin/env python3
"""Runnable Demo & 2026 Multi-Option Trade-Off Planner for Lesson 02.1: BigQuery-Native Feature Store — `FeatureGroup`, `FeatureView` & Point-in-Time Correctness.

Supports:
- `--plan` / `--dry-run` (default): Deterministic offline resource plan, 2026 GCP SKU cost estimate,
  and headless Matplotlib chart saved to `outputs/lesson_02_1_tradeoff.png`.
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

LESSON_ID = '02.1'
LESSON_TITLE = 'BigQuery-Native Feature Store — `FeatureGroup`, `FeatureView` & Point-in-Time Correctness'

OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "BigQuery-Native `FeatureGroup` + `FeatureView` (Registry Mode)",
        "sdk_abstraction": "FeatureGroup wrapping BQ Table/View",
        "latency_profile": "Zero-copy offline, cron/continuous sync to online",
        "cost_model": "$0 extra offline storage (uses existing BigQuery table)",
        "recommended_when": "All modern tabular & hybrid MLOps architectures on Google Cloud",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 12.5
    },
    {
        "option_id": "OPT_2",
        "option_name": "Dataform / dbt Materialized Point-in-Time SQL Views",
        "sdk_abstraction": "AS OF SYSTEM TIME / Windowed SQL Joins",
        "latency_profile": "Batch SQL execution (~seconds/minutes)",
        "cost_model": "BigQuery query compute only",
        "recommended_when": "Complex upstream feature transformations feeding into a `FeatureGroup`",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 28.4
    },
    {
        "option_id": "OPT_3",
        "option_name": "Legacy Offline `Featurestore` (`batch_serve_to_bq`)",
        "sdk_abstraction": "Deprecated v1 EntityType offline store",
        "latency_profile": "Minutes to hours export lag",
        "cost_model": "Duplicate managed storage charge",
        "recommended_when": "Legacy maintenance only—migrate to BigQuery-native `FeatureGroup`",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 12.5
    }
]

SDK_BLUEPRINT = '# Register a BigQuery table directly as a zero-copy FeatureGroup\nfeature_group = {\n    "name": "projects/enterprise-mlops-prod/locations/us-central1/featureGroups/customer_risk_signals",\n    "big_query": {\n        "big_query_source": {"input_uri": "bq://enterprise-mlops-prod.ml_curated.customer_risk_features"},\n        "entity_id_columns": ["customer_id"],\n    },\n}'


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
