# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0
"""Generate deterministic dual-panel engineering charts for Google ADK Advanced.

Renders seven publication-grade PNG charts under ``workshops/google-adk-advanced/assets/``
using Matplotlib's headless ``Agg`` backend so execution succeeds on Cloudtop and CI
without an X11 display server. Default numbers reflect reference operational profiles
grounded in ``workshops/google-adk-shared/adk_lab/pricing.json`` (retrieved 2026-11-24)
and the TheLook Stage 3 governed data agent workload; pass ``--metrics-json`` to
override reference profiles with live measurements.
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
    _mpl_cache = Path(tempfile.gettempdir()) / "adk_advanced_mpl"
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
    "navy": "#174ea6",
    "grid": "#dadce0",
}

DEFAULT_METRICS: dict[str, Any] = {
    "profile_label": "Reference Profile — Pricing Retrieved 2026-11-24 (TheLook Stage 3)",
    "c01": {
        "queries": 10_000,
        "input_tokens": 2_000,
        "output_tokens": 500,
        "prices": {
            "flash_lite": (0.25, 1.50),
            "flash": (0.75, 3.75),
            "argon": (4.00, 20.00),
        },
        "cascade_weights": (0.75, 0.20, 0.05),
        "hitl_stages": [
            "Turn 1\nClassify +\nDraft Tool",
            "Checkpoint\nPersist\n(Session)",
            "Process\nRestart +\nRehydrate",
            "Turn 2\nPayload\nVerify",
            "Tool Exec\n+ Final\nSynthesis",
        ],
        "hitl_ms": [420, 65, 110, 48, 390],
    },
    "c02": {
        "protocols": [
            "OpenAPIToolset\n(Direct REST)",
            "to_mcp_server\n(Streamable HTTP)",
            "to_a2a +\nRemoteA2aAgent",
        ],
        "p50_ms": [145, 210, 340],
        "p95_ms": [260, 385, 620],
        "turns": [1, 5, 10, 20, 35, 50],
        "uncached_lookup_ms_per_turn": 95.0,
        "cached_first_turn_ms": 95.0,
        "cached_subsequent_ms": 3.0,
    },
    "c03": {
        "prefix_tokens": 50_000,
        "rps": 200,
        "burndown_ratios": {
            "Uncached\n(1:1)": 1.0,
            "Gemini 3.x\n(10:1 / 0.1)": 0.1,
            "Gemini 4 Argon\n(20:1 / 0.05)": 0.05,
        },
        "models": ["gemini-3.5-\nflash-lite", "gemini-3.8-\nflash", "gemini-4-\nargon"],
        "standard_in": [0.25, 0.75, 4.00],
        "flex_in": [0.125, 0.375, 0.0],  # 0.0 = unsupported on gemini-4-argon
        "cached_in": [0.025, 0.075, 0.40],
        "batch_cached_in": [0.0125, 0.0375, 0.20],
    },
    "c04": {
        "months": [1, 2, 3, 4, 6, 9, 12],
        "monthly_new_gib": 15.0,  # 5,000-user fleet adding 15 GiB/month unpurged
        "storage_usd_per_gib_mo": 0.30,
        "retained_active_gib": 15.0,  # ledger-purged steady state
        "spanner_free_usd": 0.0,
        "backends": ["VertexAiRag\nRetrieval", "DataAgent\nToolset (BQ)", "Spanner\nVector Search"],
        "p50_latency_ms": [240, 1450, 95],
        "precision_at_5_pct": [88, 94, 91],
    },
    "c05": {
        "layer_names": [
            "Gateway\next_proc",
            "Cloud DLP\n(Repo Rule)",
            "Model Armor\nPrompt",
            "Model Armor\nResponse",
            "Egress NLC\nSemantic Gov",
        ],
        "layer_ms": [15, 18, 42, 40, 135],
        "gateway_vcpu_hr_usd": 0.085,
        "calls_per_vcpu_hr": 15_000,
        "call_volumes_k": [1, 10, 50, 100, 500],
    },
    "c06": {
        "session_seconds": 300,
        "audio_tokens_per_sec": 25,
        "audio_in_usd_1m": 3.00,
        "audio_out_usd_1m": 12.00,
        "text_in_tokens": 2_000,
        "text_out_tokens": 500,
        "text_in_usd_1m": 0.75,
        "text_out_usd_1m": 3.75,
        "trigger_modes": ["Pub/Sub\nWarm", "Pub/Sub\nCold Start", "Eventarc\nWarm", "Eventarc\nCold Start"],
        "trigger_p50_ms": [180, 1240, 220, 1310],
        "trigger_p95_ms": [340, 2150, 410, 2290],
    },
    "c07": {
        "num_runs": [1, 3, 5, 10],
        "golden_cases": 20,
        "base_pass_rate": 0.85,
        "agent_cost_per_run_usd": 0.00405,  # 2400 in ($0.75/1M) + 600 out ($3.75/1M)
        "judge_cost_per_run_usd": 0.0010125,  # 600 in + 150 out on gemini-3.8-flash
        "studio_stages": [
            "Gateway +\nIdentity",
            "DLP + Model\nArmor",
            "Memory Bank\nPreload",
            "BQ + A2A\nSpecialist",
            "agent_events\nWrite",
        ],
        "studio_ms": [38, 102, 85, 640, 28],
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
            "legend.fontsize": 8.4,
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
    """Chart 01: BaseAgent 3-Tier Cascade Spend & Resumable Payload HITL Latency."""
    c01 = metrics["c01"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 01: Custom BaseAgent Cascade Economics & Resumable Payload HITL Profile\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    q = c01["queries"]
    in_tok = c01["input_tokens"]
    out_tok = c01["output_tokens"]

    def _batch_usd(in_p: float, out_p: float) -> float:
        return q * ((in_tok * in_p + out_tok * out_p) / 1_000_000.0)

    lite_usd = _batch_usd(*c01["prices"]["flash_lite"])
    flash_usd = _batch_usd(*c01["prices"]["flash"])
    argon_usd = _batch_usd(*c01["prices"]["argon"])
    w_lite, w_flash, w_argon = c01["cascade_weights"]
    cascade_usd = w_lite * lite_usd + w_flash * flash_usd + w_argon * argon_usd
    savings_pct = (1.0 - cascade_usd / argon_usd) * 100.0

    labels = ["All-Argon\n(gemini-4-argon)", "All-Flash\n(gemini-3.8-flash)", "3-Tier Cascade\n(75/20/5 Split)"]
    vals = [argon_usd, flash_usd, cascade_usd]
    colors = [PALETTE["coral"], PALETTE["blue"], PALETTE["teal"]]
    bars = ax_l.bar(labels, vals, width=0.52, color=colors)
    for bar, val in zip(bars, vals, strict=True):
        ax_l.text(
            bar.get_x() + bar.get_width() / 2,
            val + 4.0,
            f"${val:.2f}",
            ha="center",
            va="bottom",
            fontweight="bold",
        )
    ax_l.annotate(
        f"-{savings_pct:.1f}% spend\nvs. All-Argon",
        xy=(2, cascade_usd),
        xytext=(1.45, argon_usd * 0.62),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.6},
        fontsize=9.3,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_l.set_ylabel("Total Spend per 10,000 Queries (USD)")
    ax_l.set_ylim(0, argon_usd * 1.18)
    ax_l.set_title("10,000 Queries (2,000 in / 500 out tokens)")

    # Right panel: Resumable HITL Turn 1 -> Restart -> Turn 2 breakdown
    stages = c01["hitl_stages"]
    stage_ms = c01["hitl_ms"]
    s_colors = [PALETTE["blue"], PALETTE["amber"], PALETTE["purple"], PALETTE["amber"], PALETTE["teal"]]
    bars_r = ax_r.bar(stages, stage_ms, width=0.55, color=s_colors)
    for bar, ms in zip(bars_r, stage_ms, strict=True):
        ax_r.text(
            bar.get_x() + bar.get_width() / 2,
            ms + 10,
            f"{ms} ms",
            ha="center",
            va="bottom",
            fontsize=8.6,
            fontweight="bold",
        )
    ax_r.set_ylabel("Active Processing Latency (ms, excl. human wait)")
    ax_r.set_ylim(0, max(stage_ms) * 1.24)
    ax_r.set_title("Cross-Restart Checkpoint & Payload HITL Hydration")

    fig.tight_layout()
    return _save_fig(fig, out_dir / "01_model_cascade_cost_and_resumability_profile.png")


def render_chart_02(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 02: OpenAPI vs MCP vs A2A Latency & AgentRegistry Discovery Caching."""
    c02 = metrics["c02"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 02: Enterprise Protocol Overhead & AgentRegistry Lookup Caching\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    x = np.arange(len(c02["protocols"]))
    width = 0.34
    b1 = ax_l.bar(x - width / 2, c02["p50_ms"], width=width, color=PALETTE["blue"], label="p50 Latency (ms)")
    b2 = ax_l.bar(x + width / 2, c02["p95_ms"], width=width, color=PALETTE["amber"], label="p95 Latency (ms)")
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax_l.text(bar.get_x() + bar.get_width() / 2, h + 12, f"{int(h)}", ha="center", va="bottom", fontsize=8.4, fontweight="bold")
    ax_l.set_xticks(x)
    ax_l.set_xticklabels(c02["protocols"])
    ax_l.set_ylabel("End-to-End Call Latency (ms)")
    ax_l.set_ylim(0, max(c02["p95_ms"]) * 1.2)
    ax_l.set_title("Protocol Transport Overhead (Cloud Run Same-Region)")
    ax_l.legend(loc="upper left", frameon=True)

    turns = np.array(c02["turns"], dtype=float)
    uncached = turns * c02["uncached_lookup_ms_per_turn"]
    cached = c02["cached_first_turn_ms"] + np.maximum(turns - 1.0, 0.0) * c02["cached_subsequent_ms"]

    ax_r.plot(turns, uncached, marker="o", lw=2.2, color=PALETTE["coral"], label="Uncached Registry Discovery per Turn")
    ax_r.plot(turns, cached, marker="s", lw=2.2, color=PALETTE["teal"], label="Cached AgentCard + Registry Binding")
    ax_r.fill_between(turns, cached, uncached, color=PALETTE["teal"], alpha=0.14, label="Saved Control-Plane Overhead")
    ax_r.text(50, uncached[-1] + 180, f"{int(uncached[-1])} ms", ha="right", color=PALETTE["coral"], fontweight="bold")
    ax_r.text(50, cached[-1] + 180, f"{int(cached[-1])} ms", ha="right", color=PALETTE["teal"], fontweight="bold")
    ax_r.set_xlabel("Delegated Turns in Multi-Agent Session")
    ax_r.set_ylabel("Cumulative Discovery Overhead (ms)")
    ax_r.set_ylim(0, max(uncached) * 1.18)
    ax_r.set_title("AgentRegistry Lookup Caching Across 50-Turn Session")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "02_protocol_latency_and_a2a_mcp_overhead.png")


def render_chart_03(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 03: Provisioned Throughput Cached-Token Burndown & PayGo Input Tiers."""
    c03 = metrics["c03"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.6, 5.2))
    fig.suptitle(
        "Module 03: Provisioned Throughput Cached Burndown (10:1 vs 20:1) & PayGo Tiers\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    raw_tps = c03["prefix_tokens"] * c03["rps"]
    b_labels = list(c03["burndown_ratios"].keys())
    eff_mtps = [(raw_tps * ratio) / 1_000_000.0 for ratio in c03["burndown_ratios"].values()]
    b_colors = [PALETTE["coral"], PALETTE["blue"], PALETTE["teal"]]
    bars = ax_l.bar(b_labels, eff_mtps, width=0.52, color=b_colors)
    notes = ["Baseline\n(0% saved)", "-90% GSUs\n(3.x models)", "-95% GSUs\n(Gemini 4)"]
    for bar, val, note in zip(bars, eff_mtps, notes, strict=True):
        ax_l.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.25,
            f"{val:.1f}M TPS\n{note}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    ax_l.set_ylabel("Effective Input Burndown (Million Tokens / sec)")
    ax_l.set_ylim(0, max(eff_mtps) * 1.24)
    ax_l.set_title("50k Prefix x 200 RPS Provisioned Throughput Burndown")

    # Right panel: PayGo input USD / 1M tokens across serving tiers
    x = np.arange(len(c03["models"]))
    w = 0.20
    ax_r.bar(x - 1.5 * w, c03["standard_in"], width=w, color=PALETTE["slate"], label="Standard PayGo")
    ax_r.bar(x - 0.5 * w, c03["flex_in"], width=w, color=PALETTE["blue"], label="Flex PayGo (50% off, global only)")
    ax_r.bar(x + 0.5 * w, c03["cached_in"], width=w, color=PALETTE["teal"], label="Explicit Context Cache (90% off)")
    ax_r.bar(x + 1.5 * w, c03["batch_cached_in"], width=w, color=PALETTE["purple"], label="Batch + Cache (95% off)")

    ax_r.text(2 - 0.5 * w, 0.12, "N/A", ha="center", va="bottom", fontsize=7.8, color=PALETTE["coral"], fontweight="bold")
    for idx, std_val in enumerate(c03["standard_in"]):
        ax_r.text(idx - 1.5 * w, std_val + 0.08, f"${std_val:.2f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(c03["models"])
    ax_r.set_ylabel("Input Token Cost (USD per 1M Tokens)")
    ax_r.set_ylim(0, max(c03["standard_in"]) * 1.2)
    ax_r.set_title("Vertex AI Input Pricing by Serving Tier (pricing.json)")
    ax_r.legend(loc="upper left", frameon=True, fontsize=7.9)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "03_pt_burndown_context_cache_and_paygo_tiers.png")


def render_chart_04(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 04: Sessions/Memory Bank Storage Drift & Knowledge Backend Latency/Precision."""
    c04 = metrics["c04"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 04: Sessions & Memory Bank Storage Economics & Knowledge Backends\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    months = np.array(c04["months"], dtype=float)
    unpurged_usd = months * c04["monthly_new_gib"] * c04["storage_usd_per_gib_mo"]
    purged_usd = np.full_like(months, c04["retained_active_gib"] * c04["storage_usd_per_gib_mo"])
    spanner_free = np.full_like(months, c04["spanner_free_usd"])

    ax_l.plot(months, unpurged_usd, marker="o", lw=2.2, color=PALETTE["coral"], label="Unpurged Sessions + Memory ($0.30/GiB-mo)")
    ax_l.plot(months, purged_usd, marker="s", lw=2.2, color=PALETTE["teal"], label="Ledger-Purged Rolling 30d Window (15 GiB)")
    ax_l.plot(months, spanner_free, marker="^", linestyle="--", lw=1.8, color=PALETTE["blue"], label="Optional Spanner FREE_INSTANCE (90d trial)")
    ax_l.fill_between(months, purged_usd, unpurged_usd, color=PALETTE["coral"], alpha=0.14)
    ax_l.text(12, unpurged_usd[-1] + 2.0, f"${unpurged_usd[-1]:.0f}/mo", ha="right", color=PALETTE["coral"], fontweight="bold")
    ax_l.text(12, purged_usd[-1] + 2.0, f"${purged_usd[-1]:.2f}/mo", ha="right", color=PALETTE["teal"], fontweight="bold")
    ax_l.set_xlabel("Operating Month (5,000-User Fleet, +15 GiB/mo)")
    ax_l.set_ylabel("Monthly Storage Spend (USD)")
    ax_l.set_ylim(-2, max(unpurged_usd) * 1.18)
    ax_l.set_title("Unpurged Storage Drift vs. Ledger Teardown Hygiene")
    ax_l.legend(loc="upper left", frameon=True, fontsize=8.0)

    # Right panel: Knowledge backends latency vs Precision@5
    backends = c04["backends"]
    lat = c04["p50_latency_ms"]
    prec = c04["precision_at_5_pct"]
    x = np.arange(len(backends))

    bars = ax_r.bar(x, lat, width=0.5, color=[PALETTE["blue"], PALETTE["amber"], PALETTE["teal"]], alpha=0.88, label="Median Latency (ms)")
    for bar, ms in zip(bars, lat, strict=True):
        ax_r.text(bar.get_x() + bar.get_width() / 2, ms + 35, f"{ms} ms", ha="center", va="bottom", fontweight="bold", fontsize=8.6)
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(backends)
    ax_r.set_ylabel("p50 Retrieval / Query Latency (ms)", color=PALETTE["navy"])
    ax_r.set_ylim(0, max(lat) * 1.24)

    ax_r2 = ax_r.twinx()
    ax_r2.spines["top"].set_visible(False)
    ax_r2.plot(x, prec, marker="D", lw=2.2, color=PALETTE["purple"], label="Grounded Precision@5 (%)")
    for idx, pct in enumerate(prec):
        ax_r2.text(idx, pct + 1.8, f"{pct}%", ha="center", va="bottom", color=PALETTE["purple"], fontweight="bold", fontsize=8.6)
    ax_r2.set_ylabel("Grounded Precision@5 (%)", color=PALETTE["purple"])
    ax_r2.set_ylim(70, 104)
    ax_r2.grid(False)
    ax_r.set_title("Enterprise Grounding Latency vs. Precision@5")
    l1, lb1 = ax_r.get_legend_handles_labels()
    l2, lb2 = ax_r2.get_legend_handles_labels()
    ax_r.legend(l1 + l2, lb1 + lb2, loc="lower left", frameon=True, fontsize=8.1)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "04_knowledge_backends_latency_and_storage_economics.png")


def render_chart_05(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 05: Defense-in-Depth Security Latency Stack & Gateway Policy/Cost Profile."""
    c05 = metrics["c05"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 05: Zero-Trust Defense-in-Depth Latency & Agent Gateway Economics\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    layers = c05["layer_names"]
    lms = c05["layer_ms"]
    total_ms = sum(lms)
    l_colors = [PALETTE["slate"], PALETTE["teal"], PALETTE["blue"], PALETTE["navy"], PALETTE["purple"]]
    bars = ax_l.bar(layers, lms, width=0.56, color=l_colors)
    for bar, ms in zip(bars, lms, strict=True):
        ax_l.text(bar.get_x() + bar.get_width() / 2, ms + 4, f"{ms} ms", ha="center", va="bottom", fontweight="bold", fontsize=8.6)
    ax_l.axhline(total_ms, color=PALETTE["coral"], linestyle=":", lw=1.6, label=f"Full 5-Layer Total = {total_ms} ms")
    ax_l.set_ylabel("Added Security Latency per Turn (ms)")
    ax_l.set_ylim(0, total_ms * 1.15)
    ax_l.set_title("Per-Turn Defense-in-Depth Latency Breakdown")
    ax_l.legend(loc="upper left", frameon=True)

    # Right panel: Agent Gateway callout cost scaling + Ingress (1) vs Egress (4) policy slot callout
    vols_k = np.array(c05["call_volumes_k"], dtype=float)
    cost_usd = (vols_k * 1000.0 / c05["calls_per_vcpu_hr"]) * c05["gateway_vcpu_hr_usd"]
    ax_r.plot(vols_k, cost_usd, marker="o", lw=2.3, color=PALETTE["blue"], label="Gateway Callout Cost ($0.085 / 15k calls)")
    ax_r.fill_between(vols_k, 0, cost_usd, color=PALETTE["blue"], alpha=0.12)
    for vk, usd in zip(vols_k, cost_usd, strict=True):
        if vk in (10, 100, 500):
            ax_r.text(vk, usd + 0.12, f"${usd:.2f}", ha="center", va="bottom", fontweight="bold", fontsize=8.6, color=PALETTE["navy"])
    ax_r.annotate(
        "Policy Slot Limits:\n- Ingress CLIENT_TO_AGENT: max 1 CONTENT_AUTHZ\n  (Model Armor XOR NLC Semantic Gov)\n- Egress AGENT_TO_ANYWHERE: max 4 custom authz\n  (unordered evaluation)",
        xy=(100, cost_usd[3]),
        xytext=(20, max(cost_usd) * 0.62),
        fontsize=8.2,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#f8f9fa", "edgecolor": PALETTE["slate"]},
    )
    ax_r.set_xlabel("Governed Agent Gateway Call Volume (Thousands of Calls)")
    ax_r.set_ylabel("Gateway Compute Cost (USD)")
    ax_r.set_ylim(0, max(cost_usd) * 1.24)
    ax_r.set_title("Agent Gateway Callout Cost & Policy Slot Bounds")
    ax_r.legend(loc="lower right", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "05_defense_in_depth_guardrail_latency_and_gateway_cost.png")


def render_chart_06(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 06: Gemini 3.8 Live Audio Cost Split & Ambient OIDC Push Trigger Profile."""
    c06 = metrics["c06"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 06: Gemini 3.8 Live Voice Cost Profile & Ambient OIDC Trigger Latency\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    audio_toks = c06["session_seconds"] * c06["audio_tokens_per_sec"]
    audio_in_usd = (audio_toks / 1_000_000.0) * c06["audio_in_usd_1m"]
    audio_out_usd = (audio_toks / 1_000_000.0) * c06["audio_out_usd_1m"]
    text_ctrl_usd = (
        c06["text_in_tokens"] * c06["text_in_usd_1m"] + c06["text_out_tokens"] * c06["text_out_usd_1m"]
    ) / 1_000_000.0
    total_usd = audio_in_usd + audio_out_usd + text_ctrl_usd

    cats = ["Audio Input\n(7,500 tok)", "Audio Output\n(7,500 tok)", "Text Control\n(2k in / 500 out)", "5-Min Session\nTotal"]
    vals = [audio_in_usd, audio_out_usd, text_ctrl_usd, total_usd]
    colors = [PALETTE["blue"], PALETTE["amber"], PALETTE["slate"], PALETTE["teal"]]
    bars = ax_l.bar(cats, vals, width=0.52, color=colors)
    for bar, val in zip(bars, vals, strict=True):
        ax_l.text(bar.get_x() + bar.get_width() / 2, val + 0.003, f"${val:.4f}", ha="center", va="bottom", fontweight="bold", fontsize=8.5)
    ax_l.set_ylabel("Session Cost (USD, gemini-3.8-live)")
    ax_l.set_ylim(0, total_usd * 1.24)
    ax_l.set_title("5-Minute Voice Briefing Economics (25 audio tok/s)")

    # Right panel: Pub/Sub and Eventarc OIDC push warm vs cold Cloud Run latency
    x = np.arange(len(c06["trigger_modes"]))
    w = 0.34
    b1 = ax_r.bar(x - w / 2, c06["trigger_p50_ms"], width=w, color=PALETTE["teal"], label="p50 Latency (ms)")
    b2 = ax_r.bar(x + w / 2, c06["trigger_p95_ms"], width=w, color=PALETTE["coral"], label="p95 Latency (ms)")
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax_r.text(bar.get_x() + bar.get_width() / 2, h + 45, f"{int(h)}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(c06["trigger_modes"])
    ax_r.set_ylabel("End-to-End OIDC Push Trigger Latency (ms)")
    ax_r.set_ylim(0, max(c06["trigger_p95_ms"]) * 1.2)
    ax_r.set_title("Ambient /apps/{app}/trigger/* Warm vs. Cold Start")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "06_live_audio_bandwidth_and_ambient_trigger_profile.png")


def render_chart_07(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 07: MultiRunConfig Variance Reduction vs Cost & Stage 3 Studio Telemetry."""
    c07 = metrics["c07"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 07 & Governance Studio: Multi-Run Eval Confidence & Stage 3 Telemetry\n"
        f"{metrics['profile_label']}",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )

    runs = np.array(c07["num_runs"], dtype=float)
    p = c07["base_pass_rate"]
    n_cases = c07["golden_cases"]
    ci_half_pp = 1.96 * np.sqrt(p * (1.0 - p) / (n_cases * runs)) * 100.0
    eval_usd = runs * n_cases * (c07["agent_cost_per_run_usd"] + c07["judge_cost_per_run_usd"])

    bars = ax_l.bar([f"k = {int(r)}" for r in runs], ci_half_pp, width=0.5, color=PALETTE["blue"], alpha=0.88, label="95% CI Half-Width (+/- pp)")
    for bar, hw in zip(bars, ci_half_pp, strict=True):
        ax_l.text(bar.get_x() + bar.get_width() / 2, hw + 0.4, f"+/-{hw:.1f}pp", ha="center", va="bottom", fontweight="bold", fontsize=8.5)
    ax_l.set_xlabel("MultiRunConfig(num_runs=k) over 20 Golden Cases")
    ax_l.set_ylabel("95% Pass-Rate CI Half-Width (percentage points)", color=PALETTE["blue"])
    ax_l.set_ylim(0, max(ci_half_pp) * 1.24)

    ax_l2 = ax_l.twinx()
    ax_l2.spines["top"].set_visible(False)
    ax_l2.plot(range(len(runs)), eval_usd, marker="o", lw=2.2, color=PALETTE["coral"], label="Release-Gate Eval Cost (USD)")
    for idx, usd in enumerate(eval_usd):
        ax_l2.text(idx, usd + 0.04, f"${usd:.2f}", ha="center", va="bottom", color=PALETTE["coral"], fontweight="bold", fontsize=8.4)
    ax_l2.set_ylabel("Total Eval Run Cost (USD, gemini-3.8-flash)", color=PALETTE["coral"])
    ax_l2.set_ylim(0, max(eval_usd) * 1.28)
    ax_l2.grid(False)
    ax_l.set_title("Statistical Tightening (1/sqrt(k)) vs. Eval Cost")
    l1, lb1 = ax_l.get_legend_handles_labels()
    l2, lb2 = ax_l2.get_legend_handles_labels()
    ax_l.legend(l1 + l2, lb1 + lb2, loc="upper center", frameon=True, fontsize=8.0)

    # Right panel: Stage 3 Capstone turn telemetry breakdown captured in agent_events
    stages = c07["studio_stages"]
    sms = c07["studio_ms"]
    s_colors = [PALETTE["slate"], PALETTE["coral"], PALETTE["purple"], PALETTE["blue"], PALETTE["teal"]]
    bars_r = ax_r.barh(stages[::-1], sms[::-1], height=0.54, color=s_colors[::-1])
    for bar, ms in zip(bars_r, sms[::-1], strict=True):
        ax_r.text(ms + 14, bar.get_y() + bar.get_height() / 2, f"{ms} ms", va="center", ha="left", fontweight="bold", fontsize=8.7)
    ax_r.set_xlabel("Median Turn Stage Latency Recorded in agent_events (ms)")
    ax_r.set_xlim(0, max(sms) * 1.24)
    ax_r.set_title(f"Stage 3 Capstone Turn Breakdown (Total {sum(sms)} ms)")

    fig.tight_layout()
    return _save_fig(fig, out_dir / "07_stage3_capstone_eval_variance_and_studio_telemetry.png")


def generate_all(output_dir: Path = ASSETS_DIR, metrics_json: Path | None = None) -> list[Path]:
    """Render all seven workshop PNG charts and return their output paths."""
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
        render_chart_06(metrics, output_dir),
        render_chart_07(metrics, output_dir),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate PNG charts for Google ADK Advanced.")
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
