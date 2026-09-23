#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 02.1: BigQuery-Native Feature Store — `FeatureGroup`, `FeatureView` & Point-in-Time Correctness."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "BigQuery-Native `FeatureGroup` + `FeatureView` (Registry Mode)",
        "sdk_abstraction": "FeatureGroup wrapping BQ Table/View",
        "latency_profile": "Zero-copy offline, cron/continuous sync to online",
        "cost_model": "$0 extra offline storage (uses existing BigQuery table)",
        "recommended_when": "All modern tabular & hybrid MLOps architectures on Google Cloud",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Dataform / dbt Materialized Point-in-Time SQL Views",
        "sdk_abstraction": "AS OF SYSTEM TIME / Windowed SQL Joins",
        "latency_profile": "Batch SQL execution (~seconds/minutes)",
        "cost_model": "BigQuery query compute only",
        "recommended_when": "Complex upstream feature transformations feeding into a `FeatureGroup`",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Legacy Offline `Featurestore` (`batch_serve_to_bq`)",
        "sdk_abstraction": "Deprecated v1 EntityType offline store",
        "latency_profile": "Minutes to hours export lag",
        "cost_model": "Duplicate managed storage charge",
        "recommended_when": "Legacy maintenance only\u2014migrate to BigQuery-native `FeatureGroup`",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]


def select_optimal_option_exercise(require_lowest_latency: bool = True) -> dict:
    """Exercise: Select the optimal Gemini Enterprise Agent Platform option based on SLA priority."""
    df = pd.DataFrame(OPTIONS_CATALOG)
    if require_lowest_latency:
        chosen = df.sort_values("relative_latency_score", ascending=True).iloc[0]
    else:
        chosen = df.sort_values("relative_monthly_cost_usd", ascending=True).iloc[0]
    return chosen.to_dict()


def main() -> None:
    print("=" * 84)
    print(f"EXERCISE & SOLUTION VERIFICATION: 02.1")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
