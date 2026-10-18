#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 01.3: Headless Scheduled Notebooks (`NotebookExecutionJob`) vs. Pipelines & Composer."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Headless `NotebookExecutionJob` + `Schedule`",
        "sdk_abstraction": "aiplatform.NotebookExecutionJob",
        "latency_profile": "1–2 min ephemeral spin-up",
        "cost_model": "Billed only for exact notebook runtime duration",
        "recommended_when": "Scheduled weekly EDA reports, lightweight retraining notebooks & data quality audits",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 45.6
    },
    {
        "option_id": "OPT_2",
        "option_name": "Agent Platform Pipelines (`KFP v2` `@dsl.pipeline`)",
        "sdk_abstraction": "aiplatform.PipelineJob",
        "latency_profile": "Per-component container spin-up",
        "cost_model": "$0.03 per pipeline run + step compute",
        "recommended_when": "Production multi-stage ML training, evaluation & champion/challenger deployment",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 9.0
    },
    {
        "option_id": "OPT_3",
        "option_name": "Cloud Composer (`PapermillOperator` on Airflow)",
        "sdk_abstraction": "Managed Apache Airflow on GKE",
        "latency_profile": "5–15s task dispatch (warm GKE)",
        "cost_model": "$300+/mo base Composer environment cost",
        "recommended_when": "Enterprise-wide cross-system ELT + ML orchestration",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 656.64
    }
]


def select_optimal_option_exercise(require_lowest_latency: bool = True) -> dict:
    """Exercise: Select the optimal Gemini Enterprise Agent Platform option based on SLA priority."""
    # TODO: Implement `select_optimal_option_exercise` (see solution.py for the reference implementation).
    raise NotImplementedError("TODO: Implement select_optimal_option_exercise in exercise.py")


def main() -> None:
    print("=" * 84)
    print(f"EXERCISE & SOLUTION VERIFICATION: 01.3")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
