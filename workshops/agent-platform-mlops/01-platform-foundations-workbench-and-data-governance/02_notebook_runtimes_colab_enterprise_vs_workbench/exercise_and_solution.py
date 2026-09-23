#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 01.2: Interactive Notebook Runtimes Compared — Colab Enterprise vs. Workbench Instances vs. BigQuery Studio."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
    {
        "option_id": "OPT_1",
        "option_name": "Colab Enterprise (`NotebookRuntimeTemplate`)",
        "sdk_abstraction": "Serverless Managed Runtime + Idle Auto-Shutdown",
        "latency_profile": "5\u201315s warm attachment",
        "cost_model": "Pay-per-active-second (auto-stops when idle)",
        "recommended_when": "Rapid prototyping, governed enterprise DS teams, and shared runtime templates",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 480
    },
    {
        "option_id": "OPT_2",
        "option_name": "Agent Platform Workbench Instances (`Instance`)",
        "sdk_abstraction": "Dedicated Single-Tenant GCE VM + JupyterLab",
        "latency_profile": "0s (if running) / 90s boot",
        "cost_model": "Hourly GCE VM + Persistent Disk cost",
        "recommended_when": "Heavy custom C++/CUDA libraries, multi-container local testing & custom kernels",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_3",
        "option_name": "BigQuery Studio Embedded Notebooks",
        "sdk_abstraction": "Colab Enterprise Runtime inside BigQuery Console",
        "latency_profile": "5\u201315s warm attachment",
        "cost_model": "Pay-per-active-second + BigQuery SQL bytes",
        "recommended_when": "SQL-first EDA, BigFrames feature prototyping, and BQML integration",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_4",
        "option_name": "Local VS Code / Cloudtop + Remote Agent Platform Execution",
        "sdk_abstraction": "Local IDE + CustomJob / RayCluster submission",
        "latency_profile": "0s local edit",
        "cost_model": "$0 extra notebook VM cost",
        "recommended_when": "Production MLOps software engineering & modular package authoring",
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 01.2")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
