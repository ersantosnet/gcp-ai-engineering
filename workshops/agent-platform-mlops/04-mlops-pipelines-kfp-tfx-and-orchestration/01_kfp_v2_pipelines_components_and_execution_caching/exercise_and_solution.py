#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 04.1: KFP v2 Pipelines on Agent Platform — Lightweight `@dsl.component` vs. `@dsl.container_component` & Execution Caching."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Lightweight Python `@dsl.component`",
        "sdk_abstraction": "@dsl.component(base_image=..., packages_to_install=[...])",
        "latency_profile": "Fast authoring (no `docker build` needed)",
        "cost_model": "$0.03 per `PipelineJob` run + container VM seconds",
        "recommended_when": "Rapid pipeline authoring, glue logic, evaluation gates, and custom Scikit-Learn/XGBoost components",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Custom `@dsl.container_component` (Pre-Built Docker Image)",
        "sdk_abstraction": "@dsl.container_component returning dsl.ContainerSpec",
        "latency_profile": "0s `pip` install overhead (instant container start)",
        "cost_model": "$0.03 per run + container VM seconds",
        "recommended_when": "Heavy production training steps, custom C++/CUDA operators, and strict enterprise change control",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Step Execution Caching (`enable_caching=True` vs. `False`)",
        "sdk_abstraction": "ML Metadata Input + Code Hash Lookup",
        "latency_profile": "0.1s cache hit (skips container execution!)",
        "cost_model": "$0 compute cost on cache hit",
        "recommended_when": "Iterative pipeline debugging, hyperparameter sweeps over cached feature sets, and partial retries",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 04.1")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
