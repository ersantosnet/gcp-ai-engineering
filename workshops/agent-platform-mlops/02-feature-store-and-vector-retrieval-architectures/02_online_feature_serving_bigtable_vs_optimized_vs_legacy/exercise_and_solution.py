#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 02.2: Online Feature Serving Trade-Offs — `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`) vs. Legacy vs. In-Container CPR."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "`FeatureOnlineStore` \u2014 Optimized Serving (`DedicatedServingEndpoint`)",
        "sdk_abstraction": "In-Memory Optimized Columnar/Vector Engine",
        "latency_profile": "< 2.0 ms p99",
        "cost_model": "Compute nodes + private endpoint hourly rate",
        "recommended_when": "Low-latency real-time recommendation, fraud scoring, and hybrid scalar+embedding lookups",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "`FeatureOnlineStore` \u2014 Bigtable Serving (`bigtable` spec)",
        "sdk_abstraction": "Managed Cloud Bigtable Cluster Backend",
        "latency_profile": "5.0 \u2013 10.0 ms p99",
        "cost_model": "Per Bigtable node/hour ($0.65/node/hr) + storage",
        "recommended_when": "High-velocity streaming telemetry features with frequent row overwrites",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "Legacy `Featurestore` (`EntityType` Online Serving)",
        "sdk_abstraction": "Legacy v1 Bigtable wrapper",
        "latency_profile": "6.0 \u2013 12.0 ms p99",
        "cost_model": "Legacy node pricing + duplicate offline storage",
        "recommended_when": "Legacy v1 workloads prior to migration",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "In-Container Transformation (`CustomPredictionRoutine` / Sklearn `Pipeline`)",
        "sdk_abstraction": "Stateless Python/C++ inside Serving Container",
        "latency_profile": "< 0.5 ms (in-process)",
        "cost_model": "$0 extra feature store cost",
        "recommended_when": "Stateless request-time features (`log(amount)`, `hour_of_day`, `OneHotEncoder`, text tokenization)",
        "relative_latency_score": 6.6,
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 02.2")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
