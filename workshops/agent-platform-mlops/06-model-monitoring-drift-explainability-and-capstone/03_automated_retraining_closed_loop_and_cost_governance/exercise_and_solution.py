#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Gated Automatic Retraining + Canary Promotion (Recommended Enterprise Pattern)",
        "sdk_abstraction": "Drift Alert $\\rightarrow$ Pub/Sub $\\rightarrow$ KFP PipelineJob $\\rightarrow$ ModelEvaluation Gate $\\rightarrow$ 10% Canary",
        "latency_profile": "Fully automated up to `10%` canary; auto-promotes to `100%` after 24h zero-anomaly check",
        "cost_model": "$0.03 per retraining pipeline + training compute",
        "recommended_when": "Tier-1 production fraud, churn, pricing, and recommendation systems",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Human-in-the-Loop (`HITL`) Registry Approval Gate",
        "sdk_abstraction": "Drift Alert $\\rightarrow$ KFP Trains challenger Version $\\rightarrow$ Pauses for Lead DS Approval (champion alias swap)",
        "latency_profile": "Automated training; manual sign-off for production promotion",
        "cost_model": "$0.03 per pipeline + training compute",
        "recommended_when": "Regulated credit underwriting, clinical decision support, and compliance-mandated models",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "FinOps Compute Optimization (`Spot` vs. `DWS` vs. `DeploymentResourcePool` vs. `ScaleToZeroSpec`)",
        "sdk_abstraction": "Cross-stack cost governance",
        "latency_profile": "0% accuracy loss; 60\u201390% TCO reduction",
        "cost_model": "Saves 60\u201370% on Training (`Spot`) & 70\u201390% on Serving (`Co-Hosting` / `ScaleToZero`)",
        "recommended_when": "Mandatory FinOps hygiene for every enterprise AI/ML platform team",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 06.3")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
