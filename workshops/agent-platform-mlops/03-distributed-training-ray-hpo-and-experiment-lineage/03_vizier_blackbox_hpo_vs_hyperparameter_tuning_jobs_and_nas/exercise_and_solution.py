#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 03.3: Hyperparameter & Architecture Optimization — Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`)."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Agent Platform Vizier (`StudySpec` Ask-and-Tell API)",
        "sdk_abstraction": "VizierServiceClient (SuggestTrials / CompleteTrial)",
        "latency_profile": "Milliseconds per Bayesian suggestion",
        "cost_model": "Free tier for standard studies / per-trial fee for advanced algorithms",
        "recommended_when": "Multi-objective optimization, tuning non-CustomJob targets (Ray, BQML, prompt/RAG weights, pricing rules)",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Managed `HyperparameterTuningJob`",
        "sdk_abstraction": "aiplatform.HyperparameterTuningJob",
        "latency_profile": "Spins up `max_parallel_trial_count` `CustomJob` containers",
        "cost_model": "Pay only for the underlying `CustomJob` trial VMs",
        "recommended_when": "Standard parallel hyperparameter tuning of containerized PyTorch/XGBoost/Sklearn training scripts",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "Neural Architecture Search (`NasJob` + `PyGlove`)",
        "sdk_abstraction": "aiplatform.NasJob + pyglove symbolic search spaces",
        "latency_profile": "Multi-trial reinforcement/evolutionary controller",
        "cost_model": "Trial compute + NAS controller",
        "recommended_when": "Designing custom hardware-aware Vision, Audio, or Edge neural network backbones",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 03.3")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
