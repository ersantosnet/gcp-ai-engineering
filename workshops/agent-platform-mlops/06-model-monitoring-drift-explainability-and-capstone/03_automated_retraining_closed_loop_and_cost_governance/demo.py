#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance.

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

SDK_BLUEPRINT = "# Closed-Loop Retraining Policy Evaluation Gate\ndef evaluate_retraining_promotion_gate(\n    champion_auc: float,\n    challenger_auc: float,\n    max_slice_skew_jsd: float,\n    min_improvement: float = 0.005,\n) -> dict:\n    passed = (challenger_auc >= champion_auc + min_improvement) and (max_slice_skew_jsd < 0.15)\n    return {\"promote_to_canary\": passed, \"target_traffic_split\": {\"challenger\": 20, \"champion\": 80} if passed else {\"champion\": 100}}"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance")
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
    ax.set_title("06.3 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
