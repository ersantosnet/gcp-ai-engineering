#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Headless publication-grade chart generator for Google ADK Basics lectures.

Generates six PNG figures embedded in `lectures/01_*.md` through `lectures/06_*.md`
using pricing data from `workshops/google-adk-shared/adk_lab/pricing.json` and
documented ADK 2.15 / Google Cloud service guardrails.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any

# Configure writable matplotlib cache directory and non-interactive Agg backend
# BEFORE importing pyplot so headless Cloudtop / CI executions never hang.
_DEFAULT_MPL_CACHE = Path(tempfile.gettempdir()) / "adk_basics_mplconfig"
_DEFAULT_MPL_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_DEFAULT_MPL_CACHE))

import matplotlib  # noqa: E402

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ASSETS_DIR = Path(__file__).resolve().parent
SHARED_PRICING_PATH = (
    ASSETS_DIR.parents[1] / "google-adk-shared" / "adk_lab" / "pricing.json"
)
BASELINE_SUBTITLE = (
    "Modeled from adk_lab/pricing.json & ADK 2.15 / GCP service bounds "
    "(illustrative baseline)"
)

# Colorblind-safe corporate cloud palette
BLUE = "#1A73E8"
TEAL = "#0F9D58"
AMBER = "#F29900"
RED = "#D93025"
PURPLE = "#8430CE"
SLATE = "#5F6368"
LIGHT_BG = "#F8F9FA"


def _load_pricing_data() -> dict[str, Any]:
    """Load dated Vertex AI and Agent Platform pricing via adk_lab or shared JSON."""
    try:
        from adk_lab.usage import load_pricing  # type: ignore[import-not-found]

        return dict(load_pricing())
    except ImportError:
        return json.loads(SHARED_PRICING_PATH.read_text(encoding="utf-8"))


def _estimate_model_cost(
    pricing: dict[str, Any],
    model: str,
    prompt_tokens: int,
    candidate_tokens: int,
    cached_tokens: int = 0,
) -> float:
    """Compute estimated USD token cost using adk_lab.usage when available."""
    try:
        from adk_lab.usage import estimate_usage_cost  # type: ignore[import-not-found]

        report = estimate_usage_cost(
            model,
            prompt_tokens=prompt_tokens,
            candidate_tokens=candidate_tokens,
            cached_tokens=cached_tokens,
            pricing_data=pricing,
        )
        return float(report.estimated_usd)
    except ImportError:
        entry = pricing["models"][model]
        in_rate = float(entry["input_per_1m_usd"])
        out_rate = float(entry["output_per_1m_usd"])
        discount = float(entry.get("cached_input_discount", 0.0))
        eff_cached = max(0, min(cached_tokens, prompt_tokens))
        uncached = max(0, prompt_tokens - eff_cached)
        return round(
            (uncached / 1_000_000.0) * in_rate
            + (eff_cached / 1_000_000.0) * in_rate * (1.0 - discount)
            + (candidate_tokens / 1_000_000.0) * out_rate,
            8,
        )


def _estimate_platform_cost(
    pricing: dict[str, Any],
    *,
    vcpu_hours: float = 0.0,
    memory_gib_hours: float = 0.0,
    storage_gib_months: float = 0.0,
    session_reads: int = 0,
    session_writes: int = 0,
) -> dict[str, float]:
    """Compute Agent Platform runtime & storage costs using adk_lab.usage when available."""
    try:
        from adk_lab.usage import (  # type: ignore[import-not-found]
            estimate_agent_platform_cost,
        )

        raw = estimate_agent_platform_cost(
            vcpu_hours=vcpu_hours,
            memory_gib_hours=memory_gib_hours,
            storage_gib_months=storage_gib_months,
            session_reads=session_reads,
            session_writes=session_writes,
            pricing_data=pricing,
        )
        return {k: float(v) for k, v in raw.items() if k.endswith("_usd")}
    except ImportError:
        plat = pricing["agent_platform"]
        vcpu_rate = float(plat["compute_vcpu_hour_usd"])
        mem_rate = float(plat["memory_gib_hour_usd"])
        store_rate = float(plat["storage_gib_month_usd"])
        reads_per = float(plat["session_reads_per_vcpu_hour"])
        writes_per = float(plat["session_writes_per_vcpu_hour"])
        compute_usd = vcpu_hours * vcpu_rate
        memory_usd = memory_gib_hours * mem_rate
        storage_usd = storage_gib_months * store_rate
        ops_usd = ((session_reads / reads_per) + (session_writes / writes_per)) * vcpu_rate
        return {
            "compute_usd": round(compute_usd, 8),
            "memory_usd": round(memory_usd, 8),
            "storage_usd": round(storage_usd, 8),
            "session_ops_usd": round(ops_usd, 8),
            "total_usd": round(compute_usd + memory_usd + storage_usd + ops_usd, 8),
        }


def _apply_style() -> None:
    """Configure consistent clean matplotlib visual defaults."""
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": LIGHT_BG,
            "axes.edgecolor": "#DADCE0",
            "axes.grid": True,
            "grid.color": "#E8EAED",
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
        }
    )


def _save_fig(fig: plt.Figure, out_path: Path) -> None:
    """Save figure deterministically at 160 DPI and close immediately."""
    fig.savefig(out_path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def generate_chart_01(
    out_dir: Path, pricing: dict[str, Any], metrics: dict[str, Any], subtitle: str
) -> Path:
    """Chart 01: Vertex AI GA Gemini Model Pricing & 1,000-Turn Economics."""
    models = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-argon"]
    labels = ["gemini-3.5-flash-lite\n(Low-Cost Triage)", "gemini-3.8-flash\n(Workshop Default)", "gemini-4-argon\n(Complex Reasoning)"]

    turns = int(metrics.get("m01_turns", 1000))
    prompt_per_turn = int(metrics.get("m01_prompt_tokens", 1800))
    output_per_turn = int(metrics.get("m01_output_tokens", 450))

    in_rates = [float(pricing["models"][m]["input_per_1m_usd"]) for m in models]
    out_rates = [float(pricing["models"][m]["output_per_1m_usd"]) for m in models]
    turn_costs = [
        _estimate_model_cost(
            pricing,
            m,
            prompt_tokens=turns * prompt_per_turn,
            candidate_tokens=turns * output_per_turn,
        )
        for m in models
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8))
    x = np.arange(len(models))
    width = 0.35

    b1 = ax1.bar(x - width / 2, in_rates, width, label="Input (USD / 1M tokens)", color=BLUE)
    b2 = ax1.bar(x + width / 2, out_rates, width, label="Output (USD / 1M tokens)", color=AMBER)
    ax1.set_title("Vertex AI Standard PayGo Token Rates")
    ax1.set_ylabel("USD per 1M Tokens")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9)
    ax1.set_ylim(0, max(out_rates) * 1.22)
    ax1.legend(frameon=True, facecolor="white")
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax1.annotate(
            f"${h:.2f}",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    colors = [TEAL, BLUE, PURPLE]
    bars = ax2.bar(x, turn_costs, width=0.52, color=colors)
    ax2.set_title(f"Estimated Cost for {turns:,} TheLook Turns\n({prompt_per_turn:,} in + {output_per_turn:,} out / turn)")
    ax2.set_ylabel("Total Cost (USD)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9)
    ax2.set_ylim(0, max(turn_costs) * 1.24)
    ratio = turn_costs[2] / turn_costs[0] if turn_costs[0] else 0.0
    for idx, bar in enumerate(bars):
        h = bar.get_height()
        tag = f"${h:.3f}"
        if idx == 2:
            tag += f"\n({ratio:.1f}x Lite)"
        ax2.annotate(
            tag,
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    fig.suptitle(
        "Module 01 — Vertex AI Gemini Model Economics for TheLook Analyst",
        fontsize=13,
        fontweight="bold",
        y=1.02,
    )
    fig.text(0.5, -0.02, subtitle, ha="center", fontsize=8.5, color=SLATE, style="italic")
    fig.tight_layout()
    out_path = out_dir / "01_vertex_model_cost_and_token_economics.png"
    _save_fig(fig, out_path)
    return out_path


def generate_chart_02(
    out_dir: Path, pricing: dict[str, Any], metrics: dict[str, Any], subtitle: str
) -> Path:
    """Chart 02: Schema Validation LLM Calls & Downstream Parse Failure Profile."""
    _ = pricing
    patterns = [
        "Root input_schema\nEarly Reject\n(Invalid Payload)",
        "Single-Turn\noutput_schema\n(No Tools)",
        "output_schema +\nTool + set_model_\nresponse (ADK 2.x)",
        "Unstructured Text +\nRetry Loop\n(Parse Failure)",
    ]
    llm_calls = metrics.get("m02_llm_calls", [0, 1, 2, 3.4])
    call_colors = [TEAL, BLUE, PURPLE, RED]

    contract_modes = [
        "Freeform Markdown\n+ Regex Parser",
        "Prompt-Only JSON\n(No Schema)",
        "ADK output_schema\n+ Pydantic v2",
        "Root input_schema\n+ output_schema",
    ]
    parse_fail_pct = metrics.get("m02_parse_fail_pct", [14.5, 6.2, 0.3, 0.0])
    fail_colors = [RED, AMBER, BLUE, TEAL]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 4.8))
    x1 = np.arange(len(patterns))
    bars1 = ax1.bar(x1, llm_calls, width=0.52, color=call_colors)
    ax1.set_title("LLM Calls per Request by Schema Pattern")
    ax1.set_ylabel("Mean Vertex AI LLM Calls")
    ax1.set_xticks(x1)
    ax1.set_xticklabels(patterns, fontsize=8.5)
    ax1.set_ylim(0, max(llm_calls) * 1.25)
    for bar, val in zip(bars1, llm_calls):
        lbl = "0 calls\n($0.00)" if val == 0 else f"{val:.1f}" if isinstance(val, float) else f"{val}"
        ax1.annotate(
            lbl,
            xy=(bar.get_x() + bar.get_width() / 2, val),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    x2 = np.arange(len(contract_modes))
    bars2 = ax2.bar(x2, parse_fail_pct, width=0.52, color=fail_colors)
    ax2.set_title("Downstream BigQuery Row Parse Error Rate\n(500-Row Batch Benchmark)")
    ax2.set_ylabel("Schema / Parse Error Rate (%)")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(contract_modes, fontsize=8.5)
    ax2.set_ylim(0, max(parse_fail_pct) * 1.25)
    for bar, val in zip(bars2, parse_fail_pct):
        ax2.annotate(
            f"{val:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, val),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    fig.suptitle(
        "Module 02 — Structured Contracts: Early Rejection & Schema Reliability",
        fontsize=13,
        fontweight="bold",
        y=1.02,
    )
    fig.text(0.5, -0.02, subtitle, ha="center", fontsize=8.5, color=SLATE, style="italic")
    fig.tight_layout()
    out_path = out_dir / "02_schema_validation_and_tool_contract_overhead.png"
    _save_fig(fig, out_path)
    return out_path


def generate_chart_03(
    out_dir: Path, pricing: dict[str, Any], metrics: dict[str, Any], subtitle: str
) -> Path:
    """Chart 03: BigQuery Bytes Scanned vs ADK Guardrail Cap on TheLook."""
    _ = pricing
    queries = [
        "Metadata / Schema Lookup\n(get_table_info, 0 scan)",
        "Column-Pruned KPI\n(ADK 10 MiB Floor)",
        "TheLook Revenue Join\n(orders + order_items)",
        "Unpruned SELECT *\n(products + orders + events)",
        "Break-It CROSS JOIN\n(Blocked Before Execution)",
    ]
    mib_scanned = metrics.get("m03_mib_scanned", [0.5, 10.0, 14.5, 86.0, 250.0])
    cap_mib = float(metrics.get("m03_cap_mib", 50.0))
    colors = [TEAL, BLUE, BLUE, AMBER, RED]

    fig, ax = plt.subplots(figsize=(10.8, 4.9))
    y = np.arange(len(queries))
    bars = ax.barh(y, mib_scanned, height=0.56, color=colors)
    ax.set_xscale("log")
    ax.set_xlim(0.2, 6500)
    ax.set_yticks(y)
    ax.set_yticklabels(queries, fontsize=9.5)
    ax.invert_yaxis()
    ax.set_xlabel("Bytes Scanned / Billed (MiB, Log Scale)")
    ax.set_title("BigQuery Scan Footprint on thelook_ecommerce vs. maximum_bytes_billed Cap")

    ax.axvline(10.0, color=SLATE, linestyle=":", linewidth=1.6, label="BigQuery 10 MiB Min Billing Floor (10,485,760 B)")
    ax.axvline(cap_mib, color=RED, linestyle="--", linewidth=2.0, label=f"Workshop Guardrail Cap ({cap_mib:.0f} MiB)")

    for bar, mib in zip(bars, mib_scanned):
        status = "BLOCKED" if mib > cap_mib else "ALLOWED"
        if mib < 1.0:
            label = "0 MiB billed (metadata)"
        else:
            usd = (max(mib, 10.0) / (1024.0 * 1024.0)) * 6.25
            label = f"{mib:.1f} MiB (~${usd:.5f}) [{status}]"
        ax.annotate(
            label,
            xy=(mib, bar.get_y() + bar.get_height() / 2),
            xytext=(6, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color=RED if status == "BLOCKED" else "#202124",
        )

    ax.legend(loc="upper right", frameon=True, facecolor="white", fontsize=8.8)
    fig.suptitle(
        "Module 03 — BigQueryToolset Cost Guardrails (WriteMode.BLOCKED & Byte Caps)",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.text(0.5, -0.02, subtitle, ha="center", fontsize=8.5, color=SLATE, style="italic")
    fig.tight_layout()
    out_path = out_dir / "03_bigquery_bytes_billed_and_tool_selection_profile.png"
    _save_fig(fig, out_path)
    return out_path


def generate_chart_04(
    out_dir: Path, pricing: dict[str, Any], metrics: dict[str, Any], subtitle: str
) -> Path:
    """Chart 04: Firestore Native Free-Tier Headroom & Session Backend Comparison."""
    _ = pricing
    ops = ["Document Reads\n(30-Learner Cohort)", "Document Writes\n(30-Learner Cohort)"]
    cohort_usage = metrics.get("m04_cohort_ops", [12000, 9000])
    free_limits = [50000, 20000]

    backends = [
        "InMemorySession\n(Dev / CI)",
        "FirestoreSession\n(Basics Default)",
        "DatabaseSession\n(Cloud SQL Opt-In)",
        "VertexAiSession\n(Agent Runtime)",
    ]
    p50_ms = metrics.get("m04_p50_ms", [1.0, 28.0, 18.0, 42.0])
    durability_tags = ["Volatile (RAM)", "Serverless Free Tier", "Managed SQL (Hourly)", "Managed + Memory Bank"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 4.8))
    x1 = np.arange(len(ops))
    w = 0.34
    b_use = ax1.bar(x1 - w / 2, cohort_usage, w, label="30-Learner Workshop Day (10 turns/user)", color=BLUE)
    b_lim = ax1.bar(x1 + w / 2, free_limits, w, label="Firestore Native Daily Free Tier", color=TEAL, alpha=0.85)
    ax1.set_title("Firestore Native Free-Tier Capacity Check\n(adk-basics-sessions)")
    ax1.set_ylabel("Operations per Day")
    ax1.set_xticks(x1)
    ax1.set_xticklabels(ops, fontsize=9)
    ax1.set_ylim(0, 62000)
    ax1.legend(frameon=True, facecolor="white", fontsize=8.3)
    for bar, lim in zip(b_use, free_limits):
        h = bar.get_height()
        pct = (h / lim) * 100.0
        ax1.annotate(
            f"{int(h):,}\n({pct:.0f}%)",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    for bar in b_lim:
        h = bar.get_height()
        ax1.annotate(
            f"{int(h):,}",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    y2 = np.arange(len(backends))
    bars2 = ax2.barh(y2, p50_ms, height=0.52, color=[SLATE, TEAL, AMBER, PURPLE])
    ax2.set_yticks(y2)
    ax2.set_yticklabels(backends, fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlabel("Typical Append / Get Round-Trip Latency (ms)")
    ax2.set_title("ADK 2.15 Session Backend Profile")
    ax2.set_xlim(0, 92)
    for bar, ms, tag in zip(bars2, p50_ms, durability_tags):
        ax2.annotate(
            f"{ms:.0f} ms — {tag}",
            xy=(ms, bar.get_y() + bar.get_height() / 2),
            xytext=(5, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8.3,
            fontweight="bold",
        )

    fig.suptitle(
        "Module 04 — Persistent Session Backends & Firestore Free-Tier Headroom",
        fontsize=13,
        fontweight="bold",
        y=1.02,
    )
    fig.text(0.5, -0.02, subtitle, ha="center", fontsize=8.5, color=SLATE, style="italic")
    fig.tight_layout()
    out_path = out_dir / "04_session_backend_latency_and_storage_profile.png"
    _save_fig(fig, out_path)
    return out_path


def generate_chart_05(
    out_dir: Path, pricing: dict[str, Any], metrics: dict[str, Any], subtitle: str
) -> Path:
    """Chart 05: MCP 20-Turn Discovery vs Tool Execution Overhead."""
    _ = pricing
    configs = [
        "Local FastMCP\n(Stdio Subprocess)",
        "Cloud Run MCP\n(Streamable HTTP,\nCache TTL=300s)",
        "Managed BQ MCP\n(Uncached TTL=0s,\n20x tools/list)",
        "Managed BQ MCP\n(Cached TTL=300s,\n1x tools/list)",
        "MCP Toolbox\n(ToolboxToolset,\nBound SQL)",
    ]
    discovery_s = np.array(metrics.get("m05_discovery_s", [0.22, 0.16, 3.20, 0.16, 0.12]))
    tool_exec_s = np.array(metrics.get("m05_exec_s", [0.40, 1.30, 2.40, 2.40, 2.10]))

    fig, ax = plt.subplots(figsize=(11.2, 4.9))
    x = np.arange(len(configs))
    width = 0.52

    ax.bar(x, discovery_s, width, label="MCP tools/list Discovery Overhead (s)", color=AMBER)
    ax.bar(x, tool_exec_s, width, bottom=discovery_s, label="20x tools/call Execution Time (s)", color=BLUE)

    totals = discovery_s + tool_exec_s
    ax.set_title("Cumulative 20-Turn MCP Overhead: Impact of tool_list_cache_ttl_seconds")
    ax.set_ylabel("Cumulative Time Across 20 Turns (seconds)")
    ax.set_xticks(x)
    ax.set_xticklabels(configs, fontsize=8.8)
    ax.set_ylim(0, max(totals) * 1.24)
    ax.legend(frameon=True, facecolor="white", loc="upper left")

    for idx, (disc, tot) in enumerate(zip(discovery_s, totals)):
        saved_note = ""
        if idx == 3:
            delta = totals[2] - totals[3]
            saved_note = f"\n(-{delta:.2f}s saved)"
        ax.annotate(
            f"{tot:.2f}s total\n(disc: {disc:.2f}s){saved_note}",
            xy=(x[idx], tot),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color=TEAL if idx == 3 else "#202124",
        )

    fig.suptitle(
        "Module 05 — MCP Transports, Discovery Caching & Managed BigQuery MCP",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.text(0.5, -0.02, subtitle, ha="center", fontsize=8.5, color=SLATE, style="italic")
    fig.tight_layout()
    out_path = out_dir / "05_mcp_transport_latency_and_discovery_overhead.png"
    _save_fig(fig, out_path)
    return out_path


def generate_chart_06(
    out_dir: Path, pricing: dict[str, Any], metrics: dict[str, Any], subtitle: str
) -> Path:
    """Chart 06: Stage 1 Capstone Cost Breakdown & Teardown Storage Guardrail."""
    # 100 Stage 1 capstone sessions: 4 turns/session, 1,000 in + 350 out tokens/turn
    sessions = int(metrics.get("m06_sessions", 100))
    llm_usd = _estimate_model_cost(
        pricing,
        "gemini-3.8-flash",
        prompt_tokens=sessions * 4000,
        candidate_tokens=sessions * 1400,
    )
    # 14.5 MiB average BigQuery query per session at $6.25/TiB
    bq_usd = round(sessions * (14.5 / (1024.0 * 1024.0)) * 6.25, 6)
    # Active Agent Runtime compute: 12s active per session @ 1 vCPU + 2 GiB (idle unbilled)
    active_hours = (sessions * 12.0) / 3600.0
    plat_clean = _estimate_platform_cost(
        pricing,
        vcpu_hours=active_hours * 1.0,
        memory_gib_hours=active_hours * 2.0,
        storage_gib_months=0.0,
        session_reads=sessions * 8,
        session_writes=sessions * 4,
    )
    # Forgotten unpurged Sessions + Memory Bank storage left running 30 days (1.5 GiB)
    plat_unpurged = _estimate_platform_cost(
        pricing,
        vcpu_hours=0.0,
        memory_gib_hours=0.0,
        storage_gib_months=1.5,
    )

    components = [
        "Gemini 3.8 Flash\nTokens\n(100 Sessions)",
        "BigQuery Scans\n(14.5 MiB/session,\nColumn-Pruned)",
        "Agent Runtime\nActive Compute\n(Idle Unbilled)",
        "Total w/ Clean\nadk_lab.teardown\n(0 GiB Orphaned)",
        "Orphaned Session\nStorage Risk\n(1.5 GiB x 30d)",
    ]
    values = [
        llm_usd,
        bq_usd,
        plat_clean["compute_usd"] + plat_clean["memory_usd"] + plat_clean["session_ops_usd"],
        llm_usd + bq_usd + plat_clean["total_usd"],
        plat_unpurged["storage_usd"],
    ]
    colors = [BLUE, TEAL, PURPLE, "#1E8E3E", RED]

    fig, ax = plt.subplots(figsize=(11.4, 4.9))
    x = np.arange(len(components))
    bars = ax.bar(x, values, width=0.54, color=colors)
    ax.set_title(f"Stage 1 Capstone Cost Model ({sessions} Sessions) vs. Unpurged Storage Risk")
    ax.set_ylabel("Estimated Cost (USD)")
    ax.set_xticks(x)
    ax.set_xticklabels(components, fontsize=8.8)
    ax.set_ylim(0, max(values) * 1.26)

    for idx, (bar, val) in enumerate(zip(bars, values)):
        note = "\n(Avoid via teardown.py)" if idx == 4 else ""
        ax.annotate(
            f"${val:.4f}{note}",
            xy=(bar.get_x() + bar.get_width() / 2, val),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color=RED if idx == 4 else "#202124",
        )

    fig.suptitle(
        "Module 06 — Stage 1 Capstone Budget & Mandatory Teardown Economics",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.text(0.5, -0.02, subtitle, ha="center", fontsize=8.5, color=SLATE, style="italic")
    fig.tight_layout()
    out_path = out_dir / "06_basics_capstone_turn_cost_and_runtime_budget.png"
    _save_fig(fig, out_path)
    return out_path


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and render all six workshop lecture charts."""
    parser = argparse.ArgumentParser(
        description="Generate six PNG charts for Google ADK Basics lectures."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ASSETS_DIR,
        help="Destination directory for generated PNG charts.",
    )
    parser.add_argument(
        "--metrics-json",
        type=Path,
        default=None,
        help="Optional JSON file with live-run metrics to override illustrative baselines.",
    )
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    pricing = _load_pricing_data()
    metrics: dict[str, Any] = {}
    subtitle = BASELINE_SUBTITLE
    if args.metrics_json is not None:
        metrics = json.loads(args.metrics_json.read_text(encoding="utf-8"))
        subtitle = f"Measured from live run metrics ({args.metrics_json.name}) & adk_lab/pricing.json"

    _apply_style()
    generators = (
        generate_chart_01,
        generate_chart_02,
        generate_chart_03,
        generate_chart_04,
        generate_chart_05,
        generate_chart_06,
    )
    for gen in generators:
        out = gen(args.output_dir, pricing, metrics, subtitle)
        size_kb = out.stat().st_size / 1024.0
        print(f"Generated {out.name} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
