#!/usr/bin/env python3
"""Hands-On Exercise & Reference Solution for Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`."""

from __future__ import annotations

import pandas as pd


OPTIONS_CATALOG = [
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
    print(f"EXERCISE & SOLUTION VERIFICATION: 06.2")
    print("=" * 84)
    sol_latency = select_optimal_option_exercise(require_lowest_latency=True)
    sol_cost = select_optimal_option_exercise(require_lowest_latency=False)
    print(f"  [Latency-First SLA Choice] : {sol_latency['option_name']} ({sol_latency['latency_profile']})")
    print(f"  [Cost-First FinOps Choice] : {sol_cost['option_name']} ({sol_cost['cost_model']})")
    assert sol_latency["option_id"] == "OPT_1"
    print("[PASS] Exercise & Reference Solution Verified Successfully!")


if __name__ == "__main__":
    main()
