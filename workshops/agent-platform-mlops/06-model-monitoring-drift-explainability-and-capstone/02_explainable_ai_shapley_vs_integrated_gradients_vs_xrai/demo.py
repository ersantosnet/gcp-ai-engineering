#!/usr/bin/env python3
"""Runnable Demo & Multi-Option Trade-Off Benchmark for Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`.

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
        "option_name": "Sampled Shapley (`SampledShapleyAttribution`)",
        "sdk_abstraction": "ExplanationParameters({'sampled_shapley_attribution': {'path_count': 15}})",
        "latency_profile": "`path_count` $\\times$ forward passes (`~20\u2013120ms`)",
        "cost_model": "Proportional to `path_count` replica CPU usage",
        "recommended_when": "All Tabular Models (XGBoost, Scikit-Learn, CatBoost, LightGBM) & Low-Dimensional Feature Vectors",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 360
    },
    {
        "option_id": "OPT_2",
        "option_name": "Integrated Gradients (`IntegratedGradientsAttribution`)",
        "sdk_abstraction": "ExplanationParameters({'integrated_gradients_attribution': {'step_count': 50}})",
        "latency_profile": "`step_count` gradient backward passes on GPU (`~15\u201350ms`)",
        "cost_model": "Low GPU overhead on differentiable tensors",
        "recommended_when": "Differentiable Deep Neural Networks (PyTorch / TensorFlow Text Embeddings, Multimodal & Dense Tabular DNNs)",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 240
    },
    {
        "option_id": "OPT_3",
        "option_name": "XRAI (`XraiAttribution` \u2014 Region-Based Vision XAI)",
        "sdk_abstraction": "ExplanationParameters({'xrai_attribution': {'step_count': 50}})",
        "latency_profile": "`~80\u2013250ms` (Felzenszwalb over-segmentation + IG)",
        "cost_model": "GPU vision inference cost",
        "recommended_when": "Computer Vision, Medical Imaging, Defect Inspection & Satellite Classification",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 120
    }
]

SDK_BLUEPRINT = "# Choose XAI method by model differentiability & modality, plus enable Attribution Drift Monitoring\ntabular_shapley_spec = {\"sampled_shapley_attribution\": {\"path_count\": 20}}\ndnn_ig_spec = {\"integrated_gradients_attribution\": {\"step_count\": 50}}\nvision_xrai_spec = {\"xrai_attribution\": {\"step_count\": 50}}"


def run_demo(dry_run: bool = True) -> pd.DataFrame:
    print("=" * 88)
    print("Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift \u2014 `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`")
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
    ax.set_title("06.2 \u2014 Multi-Option Cost/Architecture Comparison")
    plt.tight_layout()
    plt.close(fig)

    best_row = df.iloc[0]
    print(f"\n[3/3] Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift \u2014 `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run deterministic local trade-off simulation")
    parser.add_argument("--live", action="store_true", help="Enable live GCP SDK execution")
    args = parser.parse_args()
    df = run_demo(dry_run=not args.live)
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
