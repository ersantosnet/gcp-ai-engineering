# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0
"""Generate deterministic dual-panel engineering charts for Google ADK Agents CLI.

Renders five publication-grade PNG charts under ``workshops/google-adk-agentcli/assets/``
using Matplotlib's headless ``Agg`` backend so execution succeeds on Cloudtop and CI
without an X11 display server. Default curves model the TheLook Stage 4 Production
Lifecycle workload grounded in ``workshops/google-adk-shared/adk_lab/pricing.json``
(retrieved 2026-11-24) and ``agents-cli==1.15.0`` / ``google-adk==2.15.0``; pass
``--metrics-json`` to substitute live deployment or evaluation measurements.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any

# Configure headless Matplotlib cache and backend before importing pyplot.
if "MPLCONFIGDIR" not in os.environ:
    _mpl_cache = Path(tempfile.gettempdir()) / "adk_agentcli_mplconfig"
    _mpl_cache.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(_mpl_cache)

import matplotlib

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as plt
import numpy as np

ASSETS_DIR = Path(__file__).resolve().parent

PALETTE = {
    "blue": "#1a73e8",
    "teal": "#0f9d58",
    "amber": "#f29900",
    "coral": "#d93025",
    "purple": "#7b1fa2",
    "slate": "#5f6368",
    "light_bg": "#f8f9fa",
    "grid": "#dadce0",
}

DEFAULT_METRICS: dict[str, Any] = {
    "profile_label": (
        "Reference Profile — Pricing Retrieved 2026-11-24 "
        "(TheLook Stage 4, gemini-3.8-flash, agents-cli 1.15.0)"
    ),
    "c01": {
        "skills_count": 7,
        "full_skill_tokens": 3500,
        "l1_header_tokens": 50,
        "turns": 40,
        "input_usd_per_1m": 0.75,
        "cold_turn_sec": 2.8,
        "warm_turn_sec": 0.45,
        "inner_loop_turns": 30,
    },
    "c02": {
        "cli_pareto_task": [0.68, 0.76, 0.81, 0.84, 0.85],
        "cli_pareto_tool": [0.70, 0.77, 0.81, 0.83, 0.84],
        "py_pareto_task": [0.68, 0.79, 0.86, 0.91, 0.94],
        "py_pareto_tool": [0.70, 0.82, 0.88, 0.92, 0.95],
        "eval_inference_usd": 0.171,
        "eval_grader_usd": 0.120,
        "gepa_capped_usd": 0.85,
        "gepa_uncapped_usd": 8.50,
    },
    "c03": {
        "prs_per_week": 25,
        "pushes_per_pr": 5,
        "live_eval_run_usd": 0.291,
        "cred_labels": [
            "Static SA JSON Key\n(Unrotated)",
            "Static SA JSON Key\n(90-Day Rotation)",
            "Short-Lived Impersonation\n(Manual gcloud)",
            "Keyless WIF OIDC\n(attribute_condition)",
        ],
        "exposure_hours": [8760.0, 2160.0, 1.0, 1.0],
        "blast_score": [100, 72, 22, 8],
    },
    "c04": {
        "monthly_turns_k": [10, 50, 100, 250, 500, 1000],
        "active_sec_per_turn": 2.5,
        "compute_vcpu_hr_usd": 0.085,
        "memory_gib_hr_usd": 0.009,
        "storage_gib_mo_usd": 0.30,
        "base_storage_gib": 1.5,
        "targets_latency": [
            "Agent Runtime\n(:streamQuery)",
            "Cloud Run\n(--min-instances=1)",
            "GKE Autopilot\n(Direct Pod)",
            "GKE Autopilot +\nPreview Gateway",
        ],
        "p50_ms": [980, 920, 890, 945],
        "p95_ms": [1820, 1690, 1580, 1730],
    },
    "c05": {
        "monthly_turns": 100_000,
        "grader_usd_per_turn": 0.006,
        "sample_rates_pct": [1, 5, 10, 25, 50, 100],
        "finops_categories": [
            "Gemini Tokens\n(Standard PayGo)",
            "Gemini Tokens\n(Flex + 90% Cache)",
            "Agent Runtime\nCompute + Mem",
            "Sessions & Memory\nStorage ($0.30/GiB)",
            "BigQuery\nagent_events",
            "Online Eval\n(5% Sample)",
        ],
        "finops_monthly_usd": [412.50, 108.40, 8.40, 4.50, 1.25, 30.00],
    },
}


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": PALETTE["slate"],
            "axes.linewidth": 0.9,
            "axes.grid": True,
            "grid.color": PALETTE["grid"],
            "grid.alpha": 0.65,
            "grid.linestyle": "--",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 10,
            "axes.titlesize": 11.2,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.8,
            "xtick.labelsize": 8.8,
            "ytick.labelsize": 8.8,
            "legend.fontsize": 8.6,
        }
    )


def _save_fig(fig: plt.Figure, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def _merge_metrics(overrides: dict[str, Any] | None) -> dict[str, Any]:
    merged = json.loads(json.dumps(DEFAULT_METRICS))
    if not overrides:
        return merged
    for key, val in overrides.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key].update(val)
        else:
            merged[key] = val
    return merged


def render_chart_01(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 01: Agent Skills Progressive Disclosure Token Savings & Inner-Loop Latency."""
    c01 = metrics["c01"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 01: Agent Skills Progressive Disclosure & Inner Development Loop Latency\n"
        f"{metrics['profile_label']}",
        fontsize=12.0,
        fontweight="bold",
        y=1.03,
    )

    eager_tok = c01["skills_count"] * c01["full_skill_tokens"]
    prog_tok = c01["skills_count"] * c01["l1_header_tokens"] + c01["full_skill_tokens"]
    eager_usd = (eager_tok * c01["turns"] / 1_000_000.0) * c01["input_usd_per_1m"]
    prog_usd = (prog_tok * c01["turns"] / 1_000_000.0) * c01["input_usd_per_1m"]
    savings_pct = (1.0 - prog_tok / eager_tok) * 100.0

    labels = ["Eager Load\n(All 7 Skills Full)", "Progressive Disclosure\n(7 L1 Headers + 1 Active L2)"]
    toks_k = [eager_tok / 1000.0, prog_tok / 1000.0]
    costs = [eager_usd, prog_usd]
    x = np.arange(len(labels))
    bars = ax_l.bar(x, toks_k, width=0.5, color=[PALETTE["coral"], PALETTE["teal"]])
    for bar, tk, usd in zip(bars, toks_k, costs, strict=True):
        ax_l.text(
            bar.get_x() + bar.get_width() / 2,
            tk + 0.7,
            f"{tk:.2f}k tok/turn\n(${usd:.4f} / 40 turns)",
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
        )
    ax_l.annotate(
        f"{savings_pct:.1f}% fewer\ncontext tokens",
        xy=(1, toks_k[1] + 3.4),
        xytext=(0.52, toks_k[0] * 0.68),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.8},
        fontsize=9.5,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_l.set_xticks(x)
    ax_l.set_xticklabels(labels)
    ax_l.set_ylabel("Skill Context Overhead (Thousand Tokens / Turn)")
    ax_l.set_ylim(0, toks_k[0] * 1.28)
    ax_l.set_title("Open Agent Skills (agentskills.io): L1/L2 Token Budget")

    turns = np.arange(1, c01["inner_loop_turns"] + 1)
    cold_cum = turns * c01["cold_turn_sec"]
    warm_cum = c01["cold_turn_sec"] + (turns - 1) * c01["warm_turn_sec"]
    saved_sec = (c01["cold_turn_sec"] - c01["warm_turn_sec"]) * c01["inner_loop_turns"]

    ax_r.plot(
        turns,
        cold_cum,
        lw=2.3,
        color=PALETTE["coral"],
        marker="o",
        markevery=5,
        label=f"One-Shot agents-cli run ({c01['cold_turn_sec']:.1f}s/turn cold)",
    )
    ax_r.plot(
        turns,
        warm_cum,
        lw=2.3,
        color=PALETTE["blue"],
        marker="s",
        markevery=5,
        label=f"Persistent --start-server ({c01['warm_turn_sec']:.2f}s/turn warm)",
    )
    ax_r.fill_between(turns, warm_cum, cold_cum, color=PALETTE["teal"], alpha=0.16, label="Saved Startup Overhead")
    ax_r.annotate(
        f"{saved_sec:.1f}s saved\nover {c01['inner_loop_turns']} turns",
        xy=(c01["inner_loop_turns"], warm_cum[-1] + 1.0),
        xytext=(c01["inner_loop_turns"] * 0.68, cold_cum[-1] * 0.42),
        arrowprops={"arrowstyle": "->", "color": PALETTE["blue"], "lw": 1.6},
        fontsize=9.2,
        fontweight="bold",
        color=PALETTE["blue"],
        ha="center",
    )
    ax_r.set_xlabel("Inner-Loop Prompt Iteration")
    ax_r.set_ylabel("Cumulative CLI Turn Overhead (seconds)")
    ax_r.set_ylim(0, cold_cum[-1] * 1.15)
    ax_r.set_title("agents-cli run Cold Start vs. Persistent --start-server")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "01_skills_progressive_disclosure_and_inner_loop_latency.png")


def render_chart_02(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 02: GEPA Pareto Frontier (CLI Prompt-Only vs Python Skills) & Eval Cost."""
    c02 = metrics["c02"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 02: Quality Flywheel GEPA Pareto Frontier & Evaluation Cost Guardrails\n"
        f"{metrics['profile_label']}",
        fontsize=12.0,
        fontweight="bold",
        y=1.03,
    )

    ax_l.plot(
        c02["cli_pareto_tool"],
        c02["cli_pareto_task"],
        marker="o",
        lw=2.2,
        color=PALETTE["blue"],
        label="agents-cli eval optimize (Prompt-Only)",
    )
    ax_l.plot(
        c02["py_pareto_tool"],
        c02["py_pareto_task"],
        marker="D",
        lw=2.4,
        color=PALETTE["teal"],
        label="Python GEPARootAgentOptimizer (Prompt + SkillToolset)",
    )
    for idx in (0, 2, 4):
        ax_l.annotate(
            f"G{idx}",
            (c02["py_pareto_tool"][idx], c02["py_pareto_task"][idx]),
            textcoords="offset points",
            xytext=(6, 4),
            fontsize=8.3,
            color=PALETTE["teal"],
            fontweight="bold",
        )
    ax_l.axhline(0.85, color=PALETTE["amber"], linestyle="--", lw=1.4, label="--fail-under Task Success Gate (0.85)")
    ax_l.set_xlabel("MULTI_TURN_TOOL_USE_QUALITY (Mean Score)")
    ax_l.set_ylabel("MULTI_TURN_TASK_SUCCESS (Mean Score)")
    ax_l.set_xlim(0.65, 1.0)
    ax_l.set_ylim(0.64, 1.0)
    ax_l.set_title("GEPA Candidate Evolution Across Generations (G0–G4)")
    ax_l.legend(loc="lower right", frameon=True)

    run_total = c02["eval_inference_usd"] + c02["eval_grader_usd"]
    cats = [
        "Single Eval Run\n(20 Cases, 2 Judges)",
        "Budget-Guarded GEPA\n(max_metric_calls=40)",
        "Unbudgeted GEPA\n(max_metric_calls=400)",
    ]
    vals = [run_total, c02["gepa_capped_usd"], c02["gepa_uncapped_usd"]]
    colors = [PALETTE["blue"], PALETTE["teal"], PALETTE["coral"]]
    x = np.arange(len(cats))
    bars = ax_r.bar(x, vals, width=0.52, color=colors)
    ax_r.bar(0, c02["eval_inference_usd"], width=0.52, color=PALETTE["blue"], label="Inference ($0.171)")
    ax_r.bar(
        0,
        c02["eval_grader_usd"],
        width=0.52,
        bottom=c02["eval_inference_usd"],
        color=PALETTE["purple"],
        label="2 AutoRaters ($0.120)",
    )
    for bar, val in zip(bars, vals, strict=True):
        ax_r.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.22,
            f"${val:.3f}" if val < 0.5 else f"${val:.2f}",
            ha="center",
            va="bottom",
            fontsize=9.0,
            fontweight="bold",
        )
    ax_r.annotate(
        "10x budget cap\nprotection",
        xy=(1, c02["gepa_capped_usd"] + 0.85),
        xytext=(1.1, 5.2),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.6},
        fontsize=9.0,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(cats)
    ax_r.set_ylabel("Estimated Vertex AI Spend (USD)")
    ax_r.set_ylim(0, max(vals) * 1.18)
    ax_r.set_title("Eval Run Breakdown & GEPA Metric-Call Cap")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "02_quality_flywheel_gepa_pareto_and_eval_cost.png")


def render_chart_03(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 03: Two-Stage PR Gating CI Spend & Keyless WIF Credential Exposure."""
    c03 = metrics["c03"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 03: Two-Stage PR Gating Cost Savings & Keyless WIF Security Posture\n"
        f"{metrics['profile_label']}",
        fontsize=12.0,
        fontweight="bold",
        y=1.03,
    )

    ungated_wk = c03["prs_per_week"] * c03["pushes_per_pr"] * c03["live_eval_run_usd"]
    two_stage_wk = c03["prs_per_week"] * c03["live_eval_run_usd"]
    ci_savings_pct = (1.0 - two_stage_wk / ungated_wk) * 100.0

    ci_labels = [
        "Ungated Live Eval\n(Every Push: 125 runs/wk)",
        "Two-Stage PR Gate\n(Stage 1 Offline + 25 Staging)",
    ]
    x = np.arange(len(ci_labels))
    ax_l.bar(0, ungated_wk, width=0.5, color=PALETTE["coral"], label="Live Eval on Every Commit")
    ax_l.bar(1, 0.0, width=0.5, color=PALETTE["blue"], label="Stage 1: lint + pytest --offline ($0.00)")
    ax_l.bar(1, two_stage_wk, width=0.5, color=PALETTE["teal"], label="Stage 2: Staging Live Eval (Merge Gate)")
    ax_l.text(0, ungated_wk + 0.9, f"${ungated_wk + 1e-9:.2f} / week", ha="center", va="bottom", fontweight="bold")
    ax_l.text(1, two_stage_wk + 0.9, f"${two_stage_wk + 1e-9:.2f} / week", ha="center", va="bottom", fontweight="bold")
    ax_l.annotate(
        f"{ci_savings_pct:.1f}% CI spend\nreduction",
        xy=(1, two_stage_wk + 3.4),
        xytext=(0.55, ungated_wk * 0.65),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.8},
        fontsize=9.5,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_l.set_xticks(x)
    ax_l.set_xticklabels(ci_labels)
    ax_l.set_ylabel("Weekly CI Vertex AI Eval Spend (USD, 25 PRs/wk)")
    ax_l.set_ylim(0, ungated_wk * 1.24)
    ax_l.set_title("Two-Stage GitHub Actions / Cloud Build PR Gating")
    ax_l.legend(loc="upper right", frameon=True)

    y_pos = np.arange(len(c03["cred_labels"]))
    exp_hrs_rev = c03["exposure_hours"][::-1]
    blast_rev = c03["blast_score"][::-1]
    labels_rev = c03["cred_labels"][::-1]
    bar_colors_rev = [PALETTE["coral"], PALETTE["amber"], PALETTE["blue"], PALETTE["teal"]][::-1]
    bars_r = ax_r.barh(y_pos, exp_hrs_rev, height=0.52, color=bar_colors_rev)
    ax_r.set_xscale("log")
    for bar, hrs, blast in zip(bars_r, exp_hrs_rev, blast_rev, strict=True):
        label_txt = f"{hrs:,.0f}h TTL (risk {blast}/100)" if hrs >= 24 else f"{hrs:.0f}h OIDC TTL (risk {blast}/100)"
        ax_r.text(
            hrs * 1.3,
            bar.get_y() + bar.get_height() / 2,
            label_txt,
            va="center",
            ha="left",
            fontsize=8.5,
            fontweight="bold",
        )
    ax_r.set_yticks(y_pos)
    ax_r.set_yticklabels(labels_rev)
    ax_r.set_xlabel("Credential Lifetime Window (Hours, Log Scale)")
    ax_r.set_xlim(0.5, 500_000)
    ax_r.set_title("Credential Exposure Window: Static JSON Keys vs. Keyless WIF")

    fig.tight_layout()
    return _save_fig(fig, out_dir / "03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png")


def render_chart_04(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 04: Multi-Target Monthly Infrastructure Cost & End-to-End Latency Breakdown."""
    c04 = metrics["c04"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 04: Deployment Targets Cost Curves & Preview GKE Agent Gateway Latency\n"
        f"{metrics['profile_label']}",
        fontsize=12.0,
        fontweight="bold",
        y=1.03,
    )

    turns_k = np.array(c04["monthly_turns_k"], dtype=float)
    active_hrs = (turns_k * 1000.0 * c04["active_sec_per_turn"]) / 3600.0
    # Agent Runtime: active compute + 4 GiB active mem + storage + session ops (idle unbilled)
    rt_cost = (
        active_hrs * (c04["compute_vcpu_hr_usd"] + 4.0 * c04["memory_gib_hr_usd"])
        + c04["base_storage_gib"] * c04["storage_gib_mo_usd"]
        + (turns_k * 1000.0 / 1_000_000.0) * 0.14
    )
    # Cloud Run scale-to-zero (active CPU/RAM + Cloud SQL micro baseline)
    cr_zero = active_hrs * 0.115 + 12.0
    # Cloud Run warm min-instances=1 (730h idle floor + active)
    cr_warm = 36.0 + active_hrs * 0.085
    # GKE Autopilot 2-replica HA baseline + horizontal pod scaling at high volume
    gke_ha = 92.0 + np.maximum(0.0, (turns_k - 250.0) * 0.09)

    ax_l.plot(turns_k, rt_cost, marker="o", lw=2.4, color=PALETTE["teal"], label="Agent Runtime (Idle Unbilled)")
    ax_l.plot(turns_k, cr_zero, marker="s", lw=2.0, color=PALETTE["blue"], label="Cloud Run (Scale-to-Zero + SQL)")
    ax_l.plot(turns_k, cr_warm, marker="^", lw=2.0, linestyle="--", color=PALETTE["amber"], label="Cloud Run (--min-instances=1)")
    ax_l.plot(turns_k, gke_ha, marker="D", lw=2.1, color=PALETTE["purple"], label="GKE Autopilot (2-Replica HA)")

    idx_100k = 2
    ax_l.annotate(
        "$8.87/mo\n@ 100k turns",
        xy=(100, rt_cost[idx_100k]),
        xytext=(55, 65),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.6},
        fontsize=8.8,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_l.set_xscale("log")
    ax_l.set_xticks(turns_k)
    ax_l.set_xticklabels([f"{int(v)}k" if v < 1000 else "1M" for v in turns_k])
    ax_l.set_xlabel("Monthly TheLook Turns (Log Scale)")
    ax_l.set_ylabel("Estimated Monthly Infrastructure Cost (USD)")
    ax_l.set_ylim(0, max(gke_ha[-1], cr_zero[-1], rt_cost[-1]) * 1.18)
    ax_l.set_title("Infrastructure Cost Scaling (Excl. Gemini Token Spend)")
    ax_l.legend(loc="upper left", frameon=True, fontsize=8.2)

    targets = c04["targets_latency"]
    p50 = c04["p50_ms"]
    p95 = c04["p95_ms"]
    x = np.arange(len(targets))
    w = 0.36
    b1 = ax_r.bar(x - w / 2, p50, width=w, color=PALETTE["blue"], label="p50 Latency (ms)")
    b2 = ax_r.bar(x + w / 2, p95, width=w, color=PALETTE["amber"], label="p95 Latency (ms)")
    for bar, val in zip(b1, p50, strict=True):
        ax_r.text(bar.get_x() + bar.get_width() / 2, val + 30, f"{val}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    for bar, val in zip(b2, p95, strict=True):
        ax_r.text(bar.get_x() + bar.get_width() / 2, val + 30, f"{val}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax_r.annotate(
        "+55ms p50 / +150ms p95\n(GCPAuthzPolicy +\nModel Armor ext_proc)",
        xy=(3 + w / 2, p95[3] + 120),
        xytext=(2.15, 2120),
        arrowprops={"arrowstyle": "->", "color": PALETTE["coral"], "lw": 1.5},
        fontsize=8.2,
        fontweight="bold",
        color=PALETTE["coral"],
        ha="center",
    )
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(targets, fontsize=8.4)
    ax_r.set_ylabel("End-to-End Turn Latency (ms)")
    ax_r.set_ylim(0, 2480)
    ax_r.set_title("p50 / p95 Turn Latency by Deployment Target")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "04_deployment_targets_cost_latency_and_scaling_profile.png")


def render_chart_05(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 05: Online Eval Sampling Economics & Stage 4 FinOps Attribution Breakdown."""
    c05 = metrics["c05"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 05: Continuous Online Evaluation Sampling & Stage 4 FinOps Attribution\n"
        f"{metrics['profile_label']}",
        fontsize=12.0,
        fontweight="bold",
        y=1.03,
    )

    rates = np.array(c05["sample_rates_pct"], dtype=float)
    sample_n = c05["monthly_turns"] * (rates / 100.0)
    monthly_spend = sample_n * c05["grader_usd_per_turn"]
    # Worst-case 95% Wald CI half-width for a proportion p=0.5 (in percentage points)
    ci_half_pct = 1.96 * np.sqrt(0.25 / sample_n) * 100.0

    x = np.arange(len(rates))
    bars = ax_l.bar(
        x,
        monthly_spend,
        width=0.54,
        color=[PALETTE["blue"], PALETTE["teal"], PALETTE["blue"], PALETTE["amber"], PALETTE["amber"], PALETTE["coral"]],
        label="Monthly AutoRater Spend (USD)",
    )
    for bar, usd in zip(bars, monthly_spend, strict=True):
        ax_l.text(bar.get_x() + bar.get_width() / 2, usd + 14, f"${usd:.0f}", ha="center", va="bottom", fontsize=8.4, fontweight="bold")
    ax_l.set_xticks(x)
    ax_l.set_xticklabels([f"{int(r)}%" for r in rates])
    ax_l.set_xlabel("OnlineEvaluatorService Stratified Sampling Rate (100k turns/mo)")
    ax_l.set_ylabel("Monthly Online Grading Spend (USD)", color=PALETTE["blue"])
    ax_l.set_ylim(0, max(monthly_spend) * 1.2)

    ax_l2 = ax_l.twinx()
    ax_l2.spines["top"].set_visible(False)
    ax_l2.plot(x, ci_half_pct, marker="o", lw=2.2, color=PALETTE["purple"], label="95% CI Half-Width (+/- pp)")
    ci_offsets = {0: (0.0, 0.16), 1: (0.28, 0.14), 3: (0.0, -0.26)}
    for idx, hw in zip(x, ci_half_pct, strict=True):
        if idx in ci_offsets:
            dx, dy = ci_offsets[idx]
            ax_l2.text(idx + dx, hw + dy, f"+/-{hw:.1f}%", ha="center", va="bottom", fontsize=8.2, color=PALETTE["purple"], fontweight="bold")
    ax_l2.set_ylabel("Worst-Case 95% Confidence Half-Width (+/- %)", color=PALETTE["purple"])
    ax_l2.set_ylim(0, max(ci_half_pct) * 1.28)
    ax_l2.grid(False)
    ax_l.annotate(
        "Recommended: 5%\n$30/mo (+/-1.4% CI)\n95.0% savings vs 100%",
        xy=(1, monthly_spend[1] + 45),
        xytext=(2.35, 390),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.7},
        fontsize=8.5,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_l.set_title("Online Eval Cost vs. Drift Detection Precision")
    h1, l1 = ax_l.get_legend_handles_labels()
    h2, l2 = ax_l2.get_legend_handles_labels()
    ax_l.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, fontsize=8.0)

    cats = c05["finops_categories"]
    vals = c05["finops_monthly_usd"]
    colors_r = [PALETTE["coral"], PALETTE["teal"], PALETTE["blue"], PALETTE["amber"], PALETTE["slate"], PALETTE["purple"]]
    bars_r = ax_r.barh(cats[::-1], vals[::-1], height=0.56, color=colors_r[::-1])
    for bar, val in zip(bars_r, vals[::-1], strict=True):
        ax_r.text(val + 8, bar.get_y() + bar.get_height() / 2, f"${val:.2f}/mo", va="center", ha="left", fontsize=8.6, fontweight="bold")
    ax_r.set_xlabel("Estimated Monthly Spend (USD, 100k TheLook Turns)")
    ax_r.set_xlim(0, max(vals) * 1.25)
    ax_r.set_title("Stage 4 FinOps Attribution (Detailed & Preview FOCUS)")

    fig.tight_layout()
    return _save_fig(fig, out_dir / "05_observability_agent_events_p95_and_finops_attribution.png")


def generate_all(output_dir: Path = ASSETS_DIR, metrics_json: Path | None = None) -> list[Path]:
    """Render all five workshop PNG charts and return their output paths."""
    _configure_style()
    overrides: dict[str, Any] | None = None
    if metrics_json is not None:
        overrides = json.loads(metrics_json.read_text(encoding="utf-8"))
    metrics = _merge_metrics(overrides)
    return [
        render_chart_01(metrics, output_dir),
        render_chart_02(metrics, output_dir),
        render_chart_03(metrics, output_dir),
        render_chart_04(metrics, output_dir),
        render_chart_05(metrics, output_dir),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate PNG charts for Google ADK Agents CLI.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ASSETS_DIR,
        help="Destination directory for rendered PNG charts.",
    )
    parser.add_argument(
        "--metrics-json",
        type=Path,
        default=None,
        help="Optional JSON file overriding reference baseline metrics with live measurements.",
    )
    args = parser.parse_args(argv)
    generated = generate_all(output_dir=args.output_dir, metrics_json=args.metrics_json)
    for path in generated:
        print(f"Generated {path} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
