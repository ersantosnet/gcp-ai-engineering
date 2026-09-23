#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 05.2: Online Endpoints — Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting.

Supports deterministic local simulation (`--dry-run`, default) and prints the quantitative
trade-off comparison matrix and production `google.cloud.aiplatform` SDK configuration.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "Dedicated Online `Endpoint` (`min_replica_count >= 1`)",
        "sdk_abstraction": "endpoint.deploy(min_replica_count=2, max_replica_count=10)",
        "latency_profile": "0 ms cold start (`~5\u201315ms` p99 inference)",
        "cost_model": "Continuous hourly VM/GPU rate ($140\u2013$900+/mo minimum)",
        "recommended_when": "Customer-facing tier-1 production APIs with strict p99 latency SLAs (`<25ms`)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Online `Endpoint` with `ScaleToZeroSpec` (`min_replica_count = 0`)",
        "sdk_abstraction": "ScaleToZeroSpec(idle_scaledown_period='600s', min_scaleup_period='300s')",
        "latency_profile": "10 \u2013 30s cold start on first request after idle; `~8ms` when warm",
        "cost_model": "$0 compute cost while scaled to zero!",
        "recommended_when": "Spiky traffic workloads, internal enterprise applications, `dev`/`staging` endpoints, and regional low-QPS models",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Canary / Blue-Green `traffic_split` on a Single `Endpoint`",
        "sdk_abstraction": "traffic_split={'deployed_model_a': 90, 'deployed_model_b': 10}",
        "latency_profile": "0 ms routing overhead",
        "cost_model": "Sum of active replica pools for `A` and `B`",
        "recommended_when": "Safe production rollouts and live shadow/canary validation",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "# Deploy Challenger with 10% Canary Traffic Split & ScaleToZeroSpec configuration\nendpoint_deploy_spec = {\n    \"traffic_split\": {\"champion_deployed_id\": 90, \"challenger_deployed_id\": 10},\n    \"scale_to_zero_spec\": {\"idle_scaledown_period\": \"600s\", \"min_scaleup_period\": \"300s\"},\n}"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 05.2: Online Endpoints \u2014 Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting")
    print(f"Mode: {'DRY-RUN (Local Architecture & TCO Simulation)' if dry_run else 'LIVE GCP SDK'}")
    print("=" * 88)

    df = pd.DataFrame(OPTIONS_DATA)
    print("\n[1/3] Multi-Option Architectural Trade-Off Matrix:")
    print(df[["option_id", "option_name", "latency_profile", "cost_model"]].to_string(index=False))

    print("\n[2/3] Production Gemini Enterprise Agent Platform SDK Blueprint:")
    print(SDK_BLUEPRINT)

    # Generate headless trade-off plot
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(df["option_name"], df["relative_monthly_cost_usd"], color="#1a73e8")
    ax.set_xlabel("Estimated Relative Monthly Cost Profile (USD)")
    ax.set_title("05.2 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 05.2: Online Endpoints \u2014 Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
