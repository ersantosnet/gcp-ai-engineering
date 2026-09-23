#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Native `PipelineJobSchedule` (`create_schedule`)",
        "sdk_abstraction": "pipeline_job.create_schedule(cron='0 2 * * 0')",
        "latency_profile": "Managed cron dispatcher inside Agent Platform",
        "cost_model": "No extra scheduler fee ($0.03 per triggered `PipelineJob`)",
        "recommended_when": "Weekly/nightly scheduled model retraining and scheduled feature/evaluation audits",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Eventarc + Cloud Run / Cloud Functions Trigger",
        "sdk_abstraction": "Pub/Sub or Cloud Audit Log $\\rightarrow$ PipelineJob.submit()",
        "latency_profile": "1\u20133 seconds from event to pipeline start",
        "cost_model": "Serverless pennies per million events",
        "recommended_when": "Drift-triggered closed-loop retraining and data-arrival-driven pipelines",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "GitOps CI/CD Promotion (Cloud Build / GitHub Actions)",
        "sdk_abstraction": "Git Tag / PR Merge $\\rightarrow$ Compile KFP YAML $\\rightarrow$ Artifact Registry",
        "latency_profile": "Triggered on code/config commit",
        "cost_model": "Standard CI runner minutes",
        "recommended_when": "Continuous Delivery of ML pipelines (`CT` + `CI/CD`)",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 04.4")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
