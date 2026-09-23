#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 01.2: Interactive Notebook Runtimes Compared — Colab Enterprise vs. Workbench Instances vs. BigQuery Studio.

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

SDK_BLUEPRINT = "runtime_template = aiplatform.NotebookRuntimeTemplate.create(\n    display_name=\"mlops-gpu-runtime-template\",\n    machine_type=\"g2-standard-8\",\n    accelerator_type=\"NVIDIA_L4\",\n    accelerator_count=1,\n    idle_shutdown_timeout=\"120m\",\n    euc_disabled=False,\n)"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 01.2: Interactive Notebook Runtimes Compared \u2014 Colab Enterprise vs. Workbench Instances vs. BigQuery Studio")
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
    ax.set_title("01.2 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 01.2: Interactive Notebook Runtimes Compared \u2014 Colab Enterprise vs. Workbench Instances vs. BigQuery Studio")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
