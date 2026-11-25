# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0
"""Generate deterministic dual-panel engineering charts for Google ADK Intermediate.

Renders six publication-grade PNG charts under ``workshops/google-adk-intermediate/assets/``
using Matplotlib's headless ``Agg`` backend so execution succeeds on Cloudtop and CI
without an X11 display server. Default numbers represent reference operational profiles
grounded in ``workshops/google-adk-shared/adk_lab/pricing.json`` and the TheLook Stage 2
KPI workload; pass ``--metrics-json`` to override baseline timings with live measurements.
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
    _mpl_cache = Path(tempfile.gettempdir()) / "adk_intermediate_mplconfig"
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
    "profile_label": "Reference Baseline Profile (TheLook Stage 2, gemini-3.8-flash)",
    "c01": {
        "slice_names": ["Revenue", "Returns", "Channels", "Inventory"],
        "slice_sec": [1.35, 1.15, 1.05, 1.25],
        "join_sec": 0.12,
        "synth_sec": 0.88,
        "bq_iterations": ["Draft 1\n(CROSS JOIN)", "Draft 2\n(Explicit JOIN)", "Draft 3\n(Partition + LIMIT)"],
        "bq_scan_mb": [250.0, 28.5, 14.5],
        "bq_floor_mb": 10.0,
        "bq_cap_mb": 50.0,
    },
    "c02": {
        "worker_caps": [1, 2, 4, 8, 16],
        "throughput_items_per_min": [28, 54, 84, 90, 62],
        "quota_qpm": 90,
        "retry_initial": 1.0,
        "retry_factor": 2.0,
        "retry_max": 60.0,
        "retry_attempts": [1, 2, 3, 4, 5],
    },
    "c03": {
        "patterns": ["Workflow\nDAG", "NodeTool\n(tools=[wf])", "mode='task'\n(finish_task)", "transfer_to_\nagent"],
        "llm_turns": [1.0, 2.2, 3.0, 3.8],
        "input_tokens_per_run": [1600, 3100, 4400, 6200],
        "output_tokens_per_run": [320, 560, 740, 1050],
        "input_usd_per_1m": 0.75,
        "output_usd_per_1m": 3.75,
    },
    "c04": {
        "stages": ["Catalog Pre-Check\n(Blocked PII)", "SQL Allowlist\n(Blocked DDL)", "BQ + DLP\n(Allowed Table)", "Unguarded BQ\n(No DLP)"],
        "latency_ms": [12, 3, 485, 410],
        "cache_hit_rates": [0, 20, 40, 60, 80],
        "base_usd_per_1k": 3.90,
    },
    "c05": {
        "tool_names": ["BigQuery\nKPI Slice", "Cloud Storage\nSLA Doc", "Cloud Monitoring\nQuery Latency"],
        "tool_ms": [420, 210, 310],
        "gather_overhead_ms": 25,
    },
    "c06": {
        "capstone_stages": ["Dry-Run\nCheck", "Catalog\nAspect", "KPI Fan-Out\n+ Join", "Cloud DLP\nMask", "HITL\nResume", "Cloud\nLogging"],
        "stage_ms": [95, 14, 1480, 72, 160, 24],
        "cost_share_pct": [0.0, 0.2, 74.5, 4.3, 20.5, 0.5],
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
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "legend.fontsize": 8.8,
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
    """Chart 01: Sequential vs Parallel Fan-Out Latency & BigQuery Dry-Run Guard."""
    c01 = metrics["c01"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.2, 5.1))
    fig.suptitle(
        "Module 01: Stateful DAG Fan-Out Speedup & Cyclic BigQuery Dry-Run Guard\n"
        f"{metrics['profile_label']}",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )

    # Left panel: sequential cumulative vs parallel critical path
    seq_total = sum(c01["slice_sec"]) + c01["synth_sec"]
    par_total = max(c01["slice_sec"]) + c01["join_sec"] + c01["synth_sec"]
    speedup = seq_total / par_total

    labels = ["Sequential\n4-Slice Chain", "Tuple Fan-Out\n+ JoinNode"]
    extract_vals = [sum(c01["slice_sec"]), max(c01["slice_sec"])]
    join_vals = [0.0, c01["join_sec"]]
    synth_vals = [c01["synth_sec"], c01["synth_sec"]]
    x = np.arange(len(labels))

    ax_l.bar(x, extract_vals, width=0.52, color=PALETTE["blue"], label="BigQuery Slice Branches")
    ax_l.bar(x, join_vals, width=0.52, bottom=extract_vals, color=PALETTE["amber"], label="JoinNode Barrier")
    bottom_synth = [e + j for e, j in zip(extract_vals, join_vals, strict=True)]
    ax_l.bar(x, synth_vals, width=0.52, bottom=bottom_synth, color=PALETTE["teal"], label="Executive Synthesis")

    for idx, total in enumerate([seq_total, par_total]):
        ax_l.text(idx, total + 0.14, f"{total:.2f} s", ha="center", va="bottom", fontweight="bold")
    ax_l.annotate(
        f"{speedup:.2f}x faster\ncritical path",
        xy=(1, par_total),
        xytext=(0.45, seq_total * 0.78),
        arrowprops={"arrowstyle": "->", "color": PALETTE["teal"], "lw": 1.6},
        fontsize=9.5,
        fontweight="bold",
        color=PALETTE["teal"],
        ha="center",
    )
    ax_l.set_xticks(x)
    ax_l.set_xticklabels(labels)
    ax_l.set_ylabel("End-to-End Wall-Clock Latency (s)")
    ax_l.set_ylim(0, seq_total * 1.2)
    ax_l.set_title("4-Slice TheLook KPI Fan-Out vs. Sequential Chain")
    ax_l.legend(loc="upper right", frameon=True)

    # Right panel: BigQuery dry-run byte guard across cyclic refinement iterations
    iters = c01["bq_iterations"]
    scans = c01["bq_scan_mb"]
    bar_colors = [PALETTE["coral"] if v > c01["bq_cap_mb"] else PALETTE["teal"] for v in scans]
    bars = ax_r.bar(iters, scans, width=0.52, color=bar_colors)
    ax_r.axhline(c01["bq_cap_mb"], color=PALETTE["amber"], linestyle="--", lw=1.8, label="Dry-Run Cap (50 MB)")
    ax_r.axhline(c01["bq_floor_mb"], color=PALETTE["slate"], linestyle=":", lw=1.6, label="BQ Minimum Billing Floor (10 MB)")
    for bar, val in zip(bars, scans, strict=True):
        verdict = "route='revise'" if val > c01["bq_cap_mb"] else "route='approved'"
        ax_r.text(
            bar.get_x() + bar.get_width() / 2,
            val + 7,
            f"{val:.1f} MB\n({verdict})",
            ha="center",
            va="bottom",
            fontsize=8.6,
            fontweight="bold",
        )
    ax_r.set_ylabel("Dry-Run Estimated Scan (MB, $0.00 billed)")
    ax_r.set_ylim(0, max(scans) * 1.24)
    ax_r.set_title("Cyclic SQL Critic: Dry-Run Scan Reduction")
    ax_r.legend(loc="upper right", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "01_workflow_dag_vs_sequential_latency.png")


def render_chart_02(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 02: Dynamic Parallel Workers Cap & RetryConfig Exponential Backoff."""
    c02 = metrics["c02"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.2, 5.1))
    fig.suptitle(
        "Module 02: Bounded Dynamic Parallel Workers & RetryConfig Backoff\n"
        f"{metrics['profile_label']}",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )

    # Left panel: max_parallel_workers throughput vs quota throttling
    caps = c02["worker_caps"]
    tput = c02["throughput_items_per_min"]
    x_pos = np.arange(len(caps))
    colors = [
        PALETTE["blue"],
        PALETTE["blue"],
        PALETTE["teal"],
        PALETTE["amber"],
        PALETTE["coral"],
    ]
    bars = ax_l.bar(x_pos, tput, width=0.56, color=colors)
    ax_l.axhline(c02["quota_qpm"], color=PALETTE["coral"], linestyle="--", lw=1.7, label="Vertex / BQ Quota Ceiling (90 QPM)")
    for bar, val, k in zip(bars, tput, caps, strict=True):
        note = "Sweet spot" if k == 4 else ("429 throttle" if k == 16 else "")
        lbl = f"{val}\n{note}" if note else f"{val}"
        ax_l.text(bar.get_x() + bar.get_width() / 2, val + 2.5, lbl, ha="center", va="bottom", fontsize=8.6, fontweight="bold")
    ax_l.set_xticks(x_pos)
    ax_l.set_xticklabels([f"k = {k}" for k in caps])
    ax_l.set_xlabel("max_parallel_workers Setting")
    ax_l.set_ylabel("Effective Throughput (Categories / min)")
    ax_l.set_ylim(0, 112)
    ax_l.set_title("@node(parallel_worker=True) Concurrency vs. Quota")
    ax_l.legend(loc="upper left", frameon=True)

    # Right panel: RetryConfig deterministic vs jittered backoff delays
    attempts = np.array(c02["retry_attempts"], dtype=float)
    base_delays = np.minimum(
        c02["retry_initial"] * (c02["retry_factor"] ** (attempts - 1)),
        c02["retry_max"],
    )
    rng = np.random.default_rng(42)
    jitter_low = base_delays * 0.55
    jitter_high = np.minimum(base_delays * 1.35, c02["retry_max"])
    jitter_sample = base_delays * rng.uniform(0.7, 1.25, size=len(attempts))
    cum_det = np.cumsum(base_delays)

    ax_r.plot(attempts, base_delays, marker="o", lw=2.2, color=PALETTE["blue"], label="Deterministic Delay (jitter=0.0)")
    ax_r.fill_between(attempts, jitter_low, jitter_high, color=PALETTE["amber"], alpha=0.22, label="Jitter Envelope (jitter=1.0)")
    ax_r.plot(attempts, jitter_sample, marker="s", linestyle="--", lw=1.6, color=PALETTE["amber"], label="Sample Jittered Run")
    ax_r.plot(attempts, cum_det, marker="^", linestyle=":", lw=1.9, color=PALETTE["purple"], label="Cumulative Wait Budget (s)")
    for a, d, c in zip(attempts, base_delays, cum_det, strict=True):
        ax_r.text(a, d + 0.8, f"{d:.0f}s", ha="center", va="bottom", fontsize=8.5, color=PALETTE["blue"])
        if a in (4, 5):
            ax_r.text(a, c + 1.0, f"sum={c:.0f}s", ha="center", va="bottom", fontsize=8.3, color=PALETTE["purple"])

    ax_r.set_xticks(attempts)
    ax_r.set_xticklabels([f"Attempt {int(a)}" for a in attempts])
    ax_r.set_ylabel("Backoff Delay (seconds)")
    ax_r.set_ylim(0, max(cum_det) * 1.22)
    ax_r.set_title("RetryConfig(initial_delay=1.0, backoff_factor=2.0)")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "02_dynamic_parallel_workers_and_retry_backoff.png")


def render_chart_03(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 03: Multi-Agent Delegation LLM Turns & USD Cost per 1,000 Runs."""
    c03 = metrics["c03"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.2, 5.1))
    fig.suptitle(
        "Module 03: Multi-Agent Coordination Overhead & Cost Profile\n"
        f"{metrics['profile_label']}",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )

    patterns = c03["patterns"]
    turns = c03["llm_turns"]
    colors = [PALETTE["teal"], PALETTE["blue"], PALETTE["amber"], PALETTE["coral"]]

    # Left panel: LLM turns per task
    bars_l = ax_l.bar(patterns, turns, width=0.52, color=colors)
    for bar, val in zip(bars_l, turns, strict=True):
        ax_l.text(bar.get_x() + bar.get_width() / 2, val + 0.1, f"{val:.1f} turns", ha="center", va="bottom", fontweight="bold")
    ax_l.set_ylabel("Average LLM Round-Trips per Request")
    ax_l.set_ylim(0, max(turns) * 1.24)
    ax_l.set_title("LLM Turn Overhead by Orchestration Pattern")

    # Right panel: USD per 1,000 runs from adk_lab/pricing.json
    in_cost_1k = [
        (tok * 1000 / 1_000_000.0) * c03["input_usd_per_1m"]
        for tok in c03["input_tokens_per_run"]
    ]
    out_cost_1k = [
        (tok * 1000 / 1_000_000.0) * c03["output_usd_per_1m"]
        for tok in c03["output_tokens_per_run"]
    ]
    x = np.arange(len(patterns))
    ax_r.bar(x, in_cost_1k, width=0.52, color=PALETTE["blue"], label="Input Tokens ($0.75 / 1M)")
    ax_r.bar(x, out_cost_1k, width=0.52, bottom=in_cost_1k, color=PALETTE["purple"], label="Output Tokens ($3.75 / 1M)")
    totals = [i + o for i, o in zip(in_cost_1k, out_cost_1k, strict=True)]
    for idx, tot in enumerate(totals):
        ax_r.text(idx, tot + 0.22, f"${tot:.2f}", ha="center", va="bottom", fontweight="bold")
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(patterns)
    ax_r.set_ylabel("Estimated USD per 1,000 Invocations")
    ax_r.set_ylim(0, max(totals) * 1.24)
    ax_r.set_title("Token Spend per 1,000 TheLook Requests (gemini-3.8-flash)")
    ax_r.legend(loc="upper left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "03_delegation_patterns_latency_and_token_overhead.png")


def render_chart_04(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 04: Guardrail Pipeline Block Latency & Local Cache Savings."""
    c04 = metrics["c04"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.2, 5.1))
    fig.suptitle(
        "Module 04: Knowledge Catalog, Cloud DLP (Repo DLP-First Rule) & Local Cache\n"
        f"{metrics['profile_label']}",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )

    # Left panel: Guardrail execution latency by outcome stage
    stages = c04["stages"]
    lat_ms = c04["latency_ms"]
    bar_colors = [PALETTE["teal"], PALETTE["teal"], PALETTE["blue"], PALETTE["coral"]]
    bars = ax_l.barh(stages[::-1], lat_ms[::-1], height=0.54, color=bar_colors[::-1])
    for bar, val in zip(bars, lat_ms[::-1], strict=True):
        ax_l.text(val + 12, bar.get_y() + bar.get_height() / 2, f"{val} ms", va="center", ha="left", fontweight="bold")
    ax_l.set_xlabel("Median Path Latency (ms)")
    ax_l.set_xlim(0, max(lat_ms) * 1.25)
    ax_l.set_title("Pre-Tool Block vs. Allowed BQ + Cloud DLP Path")

    # Right panel: Local before_model_callback response cache hit-rate savings
    rates = np.array(c04["cache_hit_rates"], dtype=float)
    base_spend = c04["base_usd_per_1k"]
    effective_spend = base_spend * (1.0 - rates / 100.0)
    saved_spend = base_spend - effective_spend

    ax_r.plot(rates, effective_spend, marker="o", lw=2.3, color=PALETTE["blue"], label="Effective Model Spend ($ / 1K)")
    ax_r.fill_between(rates, effective_spend, base_spend, color=PALETTE["teal"], alpha=0.18, label="Zero-Token Local Cache Savings")
    for r, eff, sav in zip(rates, effective_spend, saved_spend, strict=True):
        ax_r.text(r, eff + 0.14, f"${eff:.2f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=PALETTE["blue"])
        if r >= 40:
            ax_r.text(r, eff + sav * 0.55, f"-${sav:.2f}", ha="center", va="center", fontsize=8.4, color=PALETTE["teal"], fontweight="bold")
    ax_r.set_xticks(rates)
    ax_r.set_xticklabels([f"{int(r)}%" for r in rates])
    ax_r.set_xlabel("Local before_model_callback Cache Hit Rate")
    ax_r.set_ylabel("USD per 1,000 Analytical Prompts")
    ax_r.set_ylim(0, base_spend * 1.2)
    ax_r.set_title("Local Response Cache Short-Circuit Cost Curve")
    ax_r.legend(loc="lower left", frameon=True)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "04_guardrail_pipeline_dlp_catalog_latency_and_blocks.png")


def render_chart_05(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 05: HITL / LRO 2-vs-3 Call Timeline & Async Parallel Tool Calling."""
    c05 = metrics["c05"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.2, 5.1))
    fig.suptitle(
        "Module 05: HITL Confirmation, LRO 2-vs-3 LLM Calls & Concurrent Async Tools\n"
        f"{metrics['profile_label']}",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )

    # Left panel: Gantt-style timeline comparing LRO pending-dict (3 calls), LRO None (2 calls), HITL confirmation (2 turns)
    rows = [
        ("HITL Confirm\n(2 Turns)", [(0.0, 0.7, PALETTE["blue"], "LLM #1"), (0.7, 0.5, PALETTE["amber"], "Pause"), (1.2, 0.5, PALETTE["teal"], "Tool"), (1.7, 0.7, PALETTE["blue"], "LLM #2")]),
        ("LRO return None\n(2 LLM Calls)", [(0.0, 0.7, PALETTE["blue"], "LLM #1"), (0.7, 0.9, PALETTE["amber"], "BQ Job"), (1.6, 0.7, PALETTE["blue"], "LLM #2")]),
        ("LRO Pending Dict\n(3 LLM Calls)", [(0.0, 0.65, PALETTE["blue"], "LLM #1"), (0.65, 0.55, PALETTE["purple"], "LLM #2\nAck"), (1.2, 0.9, PALETTE["amber"], "BQ Job"), (2.1, 0.65, PALETTE["blue"], "LLM #3")]),
    ]
    for y_idx, (label, segs) in enumerate(rows):
        for start, width, color, text in segs:
            ax_l.barh(y_idx, width, left=start, height=0.5, color=color, edgecolor="white", linewidth=1.2)
            ax_l.text(start + width / 2, y_idx, text, ha="center", va="center", color="white", fontsize=8.1, fontweight="bold")
    ax_l.set_yticks(range(len(rows)))
    ax_l.set_yticklabels([r[0] for r in rows])
    ax_l.set_xlabel("Logical Protocol Sequence Units (Turn 1 -> Pause/Poll -> Turn 2 Resume)")
    ax_l.set_xlim(0, 3.0)
    ax_l.set_title("Pause / Resume LLM Call Topology (ADK 2.15 Verified)")

    # Right panel: Sequential vs Concurrent Async Parallel Tool Calling
    tool_ms = c05["tool_ms"]
    seq_ms = sum(tool_ms)
    par_ms = max(tool_ms) + c05["gather_overhead_ms"]
    speedup = seq_ms / par_ms

    x = np.arange(2)
    ax_r.bar(0, tool_ms[0], width=0.5, color=PALETTE["blue"], label="BigQuery KPI Slice (420 ms)")
    ax_r.bar(0, tool_ms[1], width=0.5, bottom=tool_ms[0], color=PALETTE["teal"], label="Cloud Storage SLA Doc (210 ms)")
    ax_r.bar(0, tool_ms[2], width=0.5, bottom=tool_ms[0] + tool_ms[1], color=PALETTE["amber"], label="Cloud Monitoring Metric (310 ms)")

    ax_r.bar(1, max(tool_ms), width=0.5, color=PALETTE["blue"])
    ax_r.bar(1, c05["gather_overhead_ms"], width=0.5, bottom=max(tool_ms), color=PALETTE["slate"], label="Async Gather Overhead (25 ms)")

    ax_r.text(0, seq_ms + 22, f"{seq_ms} ms\n(Sequential sum)", ha="center", va="bottom", fontweight="bold")
    ax_r.text(1, par_ms + 22, f"{par_ms} ms\n({speedup:.2f}x faster)", ha="center", va="bottom", fontweight="bold", color=PALETTE["teal"])
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(["Sequential\nBlocking Tools", "Concurrent async def\nMulti-Tool Turn"])
    ax_r.set_ylabel("Tool Execution Wall-Clock Time (ms)")
    ax_r.set_ylim(0, seq_ms * 1.25)
    ax_r.set_title("Single-Turn Parallel Tool Calling Speedup")
    ax_r.legend(loc="upper right", frameon=True, fontsize=8.3)

    fig.tight_layout()
    return _save_fig(fig, out_dir / "05_hitl_lro_and_parallel_tools_timeline.png")


def render_chart_06(metrics: dict[str, Any], out_dir: Path) -> Path:
    """Chart 06: Stage 2 Capstone Profile & Legacy 1.x vs ADK 2.15 Feature Matrix."""
    c06 = metrics["c06"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13.4, 5.2))
    fig.suptitle(
        "Module 06 & Appendix m90: Stage 2 Capstone Profile & 1.x -> 2.15 Migration Matrix\n"
        f"{metrics['profile_label']}",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )

    # Left panel: Capstone Stage 2 latency and cost share across 6 stages
    stages = c06["capstone_stages"]
    stage_ms = c06["stage_ms"]
    cost_pct = c06["cost_share_pct"]
    x = np.arange(len(stages))

    bars = ax_l.bar(x, stage_ms, width=0.55, color=PALETTE["blue"], alpha=0.88, label="Stage Latency (ms)")
    ax_l.set_xticks(x)
    ax_l.set_xticklabels(stages, fontsize=8.4)
    ax_l.set_ylabel("Median Stage Latency (ms)", color=PALETTE["blue"])
    ax_l.set_ylim(0, max(stage_ms) * 1.24)
    for bar, ms in zip(bars, stage_ms, strict=True):
        ax_l.text(bar.get_x() + bar.get_width() / 2, ms + 28, f"{ms}ms", ha="center", va="bottom", fontsize=8.2, fontweight="bold")

    ax_l2 = ax_l.twinx()
    ax_l2.spines["top"].set_visible(False)
    ax_l2.plot(x, cost_pct, marker="o", lw=2.1, color=PALETTE["coral"], label="Cost Share (%)")
    ax_l2.set_ylabel("Share of Total Run Cost (%)", color=PALETTE["coral"])
    ax_l2.set_ylim(0, 100)
    ax_l2.grid(False)
    ax_l.set_title("Capstone l06_1 Stage Latency & Cost Share")
    lines_1, lbls_1 = ax_l.get_legend_handles_labels()
    lines_2, lbls_2 = ax_l2.get_legend_handles_labels()
    ax_l.legend(lines_1 + lines_2, lbls_1 + lbls_2, loc="upper right", frameon=True)

    # Right panel: Capability parity heatmap (0 = Unsupported/Broken, 1 = Partial/Deprecated, 2 = Native ADK 2.15)
    features = [
        "Dynamic Routing\n(Event route)",
        "Bounded Workers\n(max_parallel)",
        "Mid-Graph Resume\n(RequestInput)",
        "run_live() Audio\nCompatibility",
        "Typed Persistent\nJoin (JoinNode)",
        "Zero Deprecation\nWarnings (2.15)",
    ]
    arch_cols = ["Sequential\nAgent", "Parallel\nAgent", "Loop\nAgent", "ADK 2.15\nWorkflow"]
    matrix = np.array(
        [
            [0, 0, 1, 2],
            [0, 0, 0, 2],
            [1, 0, 1, 2],
            [1, 0, 0, 2],
            [0, 1, 0, 2],
            [0, 0, 0, 2],
        ]
    )
    cmap = matplotlib.colors.ListedColormap(["#fce8e6", "#fef7e0", "#e6f4ea"])
    ax_r.imshow(matrix, cmap=cmap, aspect="auto", vmin=0, vmax=2)
    ax_r.grid(False)
    ax_r.set_xticks(np.arange(len(arch_cols)))
    ax_r.set_xticklabels(arch_cols, fontsize=8.8, fontweight="bold")
    ax_r.set_yticks(np.arange(len(features)))
    ax_r.set_yticklabels(features, fontsize=8.6)
    cell_labels = {0: "No", 1: "Limited", 2: "Native"}
    text_colors = {0: PALETTE["coral"], 1: "#b06000", 2: PALETTE["teal"]}
    for row in range(matrix.shape[0]):
        for col in range(matrix.shape[1]):
            val = int(matrix[row, col])
            ax_r.text(col, row, cell_labels[val], ha="center", va="center", color=text_colors[val], fontweight="bold", fontsize=8.8)
    for edge in range(matrix.shape[0] + 1):
        ax_r.axhline(edge - 0.5, color="white", linewidth=2)
    for edge in range(matrix.shape[1] + 1):
        ax_r.axvline(edge - 0.5, color="white", linewidth=2)
    ax_r.set_title("Legacy 1.x Agents (m90) vs. ADK 2.15 Workflow")

    fig.tight_layout()
    return _save_fig(fig, out_dir / "06_stage2_capstone_kpi_workflow_profile_and_migration.png")


def generate_all(output_dir: Path = ASSETS_DIR, metrics_json: Path | None = None) -> list[Path]:
    """Render all six workshop PNG charts and return their output paths."""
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
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate PNG charts for Google ADK Intermediate.")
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
