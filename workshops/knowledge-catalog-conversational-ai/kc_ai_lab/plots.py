# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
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
"""Headless Matplotlib (`Agg`, `dpi=100`) visualization helpers for lessons and notebooks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DEFAULT_DPI: int = 100
PALETTE: tuple[str, ...] = ("#1A73E8", "#34A853", "#FBBC04", "#EA4335", "#9334E6", "#00ACC1")


def finalize_figure(fig: Any, *, output_path: Path | None = None, close: bool = True) -> Any:
    """Save figure at `dpi=100` when `output_path` is provided and close cleanly on headless hosts."""
    fig.tight_layout()
    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=DEFAULT_DPI, bbox_inches="tight")
    if close:
        plt.close(fig)
    return fig


def plot_context_compression(
    labels: Sequence[str],
    raw_tokens: Sequence[float],
    context_tokens: Sequence[float],
    *,
    title: str = "lookup_entry vs lookup_context Token Footprint",
    output_path: Path | None = None,
    close: bool = True,
) -> Any:
    """Plot side-by-side raw aspect JSON tokens vs compressed `lookup_context` YAML tokens."""
    fig, ax = plt.subplots(figsize=(7.5, 4.0), dpi=DEFAULT_DPI)
    x = list(range(len(labels)))
    width = 0.36
    ax.bar([i - width / 2 for i in x], raw_tokens, width, label="lookup_entry (raw)", color=PALETTE[3])
    ax.bar(
        [i + width / 2 for i in x],
        context_tokens,
        width,
        label="lookup_context (YAML)",
        color=PALETTE[0],
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.set_ylabel("Estimated Tokens")
    ax.set_title(title)
    ax.legend(frameon=False)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    return finalize_figure(fig, output_path=output_path, close=close)


def plot_ablation_lift(
    tiers: Sequence[str],
    accuracies: Sequence[float],
    ci_lows: Sequence[float] | None = None,
    ci_highs: Sequence[float] | None = None,
    *,
    title: str = "4-Tier Knowledge Catalog NL2SQL Execution Accuracy",
    output_path: Path | None = None,
    close: bool = True,
) -> Any:
    """Plot 4-tier grounding accuracy with optional paired bootstrap confidence interval bars."""
    fig, ax = plt.subplots(figsize=(7.5, 4.0), dpi=DEFAULT_DPI)
    x = list(range(len(tiers)))
    colors = [PALETTE[i % len(PALETTE)] for i in x]
    yerr = None
    if ci_lows is not None and ci_highs is not None:
        yerr = [
            [max(0.0, a - lo) for a, lo in zip(accuracies, ci_lows, strict=True)],
            [max(0.0, hi - a) for a, hi in zip(accuracies, ci_highs, strict=True)],
        ]
    ax.bar(x, accuracies, color=colors, yerr=yerr, capsize=5)
    ax.set_ylim(0.0, 1.08)
    ax.set_xticks(x)
    ax.set_xticklabels(tiers, rotation=12, ha="right")
    ax.set_ylabel("Execution Accuracy")
    ax.set_title(title)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    return finalize_figure(fig, output_path=output_path, close=close)


def plot_dq_scorecard(
    dimensions: Sequence[str],
    scores: Sequence[float],
    *,
    threshold: float = 0.95,
    title: str = "Auto Data Quality 7-Dimension Scorecard",
    output_path: Path | None = None,
    close: bool = True,
) -> Any:
    """Plot horizontal Auto DQ dimension pass rates with an AI-readiness threshold line."""
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=DEFAULT_DPI)
    colors = [PALETTE[1] if s >= threshold else PALETTE[3] for s in scores]
    ax.barh(list(dimensions), list(scores), color=colors)
    ax.axvline(threshold, color="#202124", linestyle="--", linewidth=1.2, label=f"Gate ({threshold:.0%})")
    ax.set_xlim(0.0, 1.05)
    ax.set_xlabel("Pass Rate")
    ax.set_title(title)
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    return finalize_figure(fig, output_path=output_path, close=close)


def plot_finops_breakdown(
    categories: Sequence[str],
    costs_usd: Sequence[float],
    *,
    title: str = "Estimated Monthly Workload Cost Breakdown (USD)",
    output_path: Path | None = None,
    close: bool = True,
) -> Any:
    """Plot FinOps cost breakdown bar chart across scan, catalog, and LLM token components."""
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=DEFAULT_DPI)
    ax.bar(list(categories), list(costs_usd), color=PALETTE[: len(categories)])
    ax.set_ylabel("USD")
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=15)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    return finalize_figure(fig, output_path=output_path, close=close)
