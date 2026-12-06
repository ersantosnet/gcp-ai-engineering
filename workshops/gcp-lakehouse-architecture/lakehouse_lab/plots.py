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
"""Headless (`Agg`) Matplotlib visualization helpers for Lakehouse FinOps and storage curves."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402


def configure_plot_style() -> None:
    """Apply clean, compact headless styling suitable for Cloudtop CLI and notebooks."""
    matplotlib.use("Agg")
    plt.rcParams.update(
        {
            "figure.dpi": 100,
            "savefig.dpi": 100,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "font.size": 10,
        }
    )


def save_figure(fig: Any, path: Path) -> Path:
    """Persist `fig` to `path` (creating parent dirs) and always close it to free memory."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        fig.tight_layout()
        fig.savefig(target, dpi=100, bbox_inches="tight")
    finally:
        plt.close(fig)
    return target


def plot_medallion_comparison(
    rows: Sequence[Mapping[str, Any]],
    output_path: Path,
) -> Path:
    """Render a side-by-side bar chart comparing 4-way Medallion storage amplification."""
    if not rows:
        raise ValueError("`rows` must contain at least one Medallion pattern record.")
    configure_plot_style()
    labels = [str(r["pattern"]).replace("_", " ").title() for r in rows]
    eff_tb = [float(r["effective_total_tb"]) for r in rows]
    amp = [float(r["amplification_factor"]) for r in rows]
    palette = ["#1a73e8", "#34a853", "#f9ab00", "#9334e6"]

    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    try:
        bars = ax.bar(labels, eff_tb, color=[palette[i % len(palette)] for i in range(len(labels))])
        ax.set_ylabel("Effective Storage (TiB)")
        ax.set_title("4-Way Medallion Storage Footprint & Amplification")
        for bar, factor in zip(bars, amp, strict=True):
            height = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                height,
                f"{factor:.2f}x",
                ha="center",
                va="bottom",
                fontsize=9,
            )
    except Exception:
        plt.close(fig)
        raise
    return save_figure(fig, output_path)


def plot_small_file_curve(
    curve: Sequence[Mapping[str, Any]],
    output_path: Path,
) -> Path:
    """Render a log-scale Iceberg small-file metadata planning overhead curve."""
    if not curve:
        raise ValueError("`curve` must contain at least one small-file planning point.")
    configure_plot_style()
    counts = [int(pt["file_count"]) for pt in curve]
    overhead_ms = [float(pt["planning_overhead_ms"]) for pt in curve]

    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    try:
        ax.plot(counts, overhead_ms, marker="o", linewidth=2.0, color="#d93025")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("Data File Count (log scale)")
        ax.set_ylabel("Metadata Planning Overhead (ms, log scale)")
        ax.set_title("Iceberg Small-File Problem: Analytical Planning Overhead Curve")
    except Exception:
        plt.close(fig)
        raise
    return save_figure(fig, output_path)


__all__ = [
    "configure_plot_style",
    "plot_medallion_comparison",
    "plot_small_file_curve",
    "save_figure",
]
