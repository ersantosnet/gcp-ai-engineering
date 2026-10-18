#!/usr/bin/env python3
"""Runnable Demo & 2026 Multi-Option Trade-Off Planner for Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs.

Supports:
- `--plan` / `--dry-run` (default): Deterministic offline resource plan, 2026 GCP SKU cost estimate,
  and headless Matplotlib chart saved to `outputs/lesson_06_2_tradeoff.png`.
- `--live --yes-i-accept-costs`: Real `google.cloud.aiplatform` SDK initialization & resource verification
  guarded by `mlops_lab.cost_guard` and `mlops_lab.preflight`.
- `--teardown`: Removes any lesson resources recorded in `.mlops_lab_state.json`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import pandas as pd

_MLOPS_ROOT = Path(__file__).resolve().parents[2]
if str(_MLOPS_ROOT) not in sys.path:
    sys.path.insert(0, str(_MLOPS_ROOT))

from mlops_lab import (
    build_resource_labels,
    estimate_live_run_cost_usd,
    execute_live_sdk_verification,
    load_preflight_config,
    normalize_options_pricing,
    save_tradeoff_chart,
    teardown_lesson_resources,
)

LESSON_ID = '06.2'
LESSON_TITLE = 'Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs'

OPTIONS_DATA = [
    {
        "option_id": "OPT_1",
        "option_name": "Sampled Shapley (`SampledShapleyAttribution`)",
        "sdk_abstraction": "ExplanationParameters({'sampled_shapley_attribution': {'path_count': 15}})",
        "latency_profile": "`path_count` $\\times$ forward passes (`~20–120ms`)",
        "cost_model": "Proportional to `path_count` replica CPU usage",
        "recommended_when": "All Tabular Models (XGBoost, Scikit-Learn, CatBoost, LightGBM) & Low-Dimensional Feature Vectors",
        "relative_latency_score": 2.4,
        "relative_monthly_cost_usd": 61.98
    },
    {
        "option_id": "OPT_2",
        "option_name": "Integrated Gradients (`IntegratedGradientsAttribution`)",
        "sdk_abstraction": "ExplanationParameters({'integrated_gradients_attribution': {'step_count': 50}})",
        "latency_profile": "`step_count` gradient backward passes on GPU (`~15–50ms`)",
        "cost_model": "Low GPU overhead on differentiable tensors",
        "recommended_when": "Differentiable Deep Neural Networks (PyTorch / TensorFlow Text Embeddings, Multimodal & Dense Tabular DNNs)",
        "relative_latency_score": 3.8,
        "relative_monthly_cost_usd": 169.4
    },
    {
        "option_id": "OPT_3",
        "option_name": "XRAI (`XraiAttribution` — Region-Based Vision XAI)",
        "sdk_abstraction": "ExplanationParameters({'xrai_attribution': {'step_count': 50}})",
        "latency_profile": "`~80–250ms` (Felzenszwalb over-segmentation + IG)",
        "cost_model": "GPU vision inference cost",
        "recommended_when": "Computer Vision, Medical Imaging, Defect Inspection & Satellite Classification",
        "relative_latency_score": 5.2,
        "relative_monthly_cost_usd": 169.4
    }
]

SDK_BLUEPRINT = '# Choose XAI method by model differentiability & modality, plus enable Attribution Drift Monitoring\ntabular_shapley_spec = {"sampled_shapley_attribution": {"path_count": 20}}\ndnn_ig_spec = {"integrated_gradients_attribution": {"step_count": 50}}\nvision_xrai_spec = {"xrai_attribution": {"step_count": 50}}'


def run_demo(
    live: bool = False,
    yes_i_accept_costs: bool = False,
    project: str | None = None,
    location: str | None = None,
) -> pd.DataFrame:
    config = load_preflight_config(project_override=project, location_override=location)
    labels = build_resource_labels(LESSON_ID, component="demo")
    run_est = estimate_live_run_cost_usd(LESSON_ID)

    print("=" * 88)
    print(f"Lesson {LESSON_ID}: {LESSON_TITLE}")
    print(f"Mode: {'LIVE GCP SDK (--live --yes-i-accept-costs)' if live else 'OFFLINE PLAN & 2026 FINOPS SIMULATION (--plan)'}")
    print(f"Resource Labels: {labels} | Single-Run Estimate: ${run_est['estimated_single_run_usd']:.2f} USD")
    print("=" * 88)

    if live:
        execute_live_sdk_verification(LESSON_ID, config=config, yes_i_accept_costs=yes_i_accept_costs)

    normalized_options = normalize_options_pricing(OPTIONS_DATA)
    df = pd.DataFrame(normalized_options)
    print("\n[1/3] Multi-Option Architectural Trade-Off & 2026 GCP Pricing Matrix:")
    print(
        df[["option_id", "option_name", "latency_profile", "relative_monthly_cost_usd", "cost_model"]].to_string(
            index=False
        )
    )

    print("\n[2/3] Production Gemini Enterprise Agent Platform SDK Blueprint:")
    print(SDK_BLUEPRINT)

    chart_path = save_tradeoff_chart(df, LESSON_ID, LESSON_TITLE, __file__)
    best_row = df.iloc[0]
    print(f"\n[3/3] Saved Trade-Off Visualization: {chart_path.relative_to(Path(__file__).resolve().parent)}")
    print(f"      Default Primary Recommendation: {best_row['option_name']} ({best_row['recommended_when']})")
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=f"Lesson {LESSON_ID}: {LESSON_TITLE}")
    parser.add_argument("--plan", action="store_true", default=True, help="Run offline resource & cost planner (default)")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Alias for --plan")
    parser.add_argument("--live", action="store_true", help="Execute live against Google Cloud Vertex AI / Agent Platform")
    parser.add_argument(
        "--yes-i-accept-costs",
        action="store_true",
        help="Confirm cloud billing when running with --live",
    )
    parser.add_argument("--teardown", action="store_true", help="Tear down resources recorded for this lesson")
    parser.add_argument("--project", type=str, default=None, help="Override GOOGLE_CLOUD_PROJECT")
    parser.add_argument("--location", type=str, default=None, help="Override GOOGLE_CLOUD_LOCATION")
    args = parser.parse_args()

    if args.teardown:
        teardown_lesson_resources(LESSON_ID, live=args.live)
        return

    df = run_demo(
        live=args.live,
        yes_i_accept_costs=args.yes_i_accept_costs,
        project=args.project,
        location=args.location,
    )
    assert len(df) >= 3, "Expected at least 3 competing platform options in trade-off matrix"


if __name__ == "__main__":
    main()
