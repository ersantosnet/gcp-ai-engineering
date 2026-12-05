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
"""Headless-safe Matplotlib helpers capped at 100 DPI for compact notebooks and Cloudtop CLI runs."""

from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

DEFAULT_DPI: int = 100


def _in_interactive_ipython_kernel() -> bool:
    if "ipykernel" not in sys.modules:
        return False
    try:
        from IPython import get_ipython  # type: ignore[import-not-found]

        ip = get_ipython()
        return ip is not None and "IPKernelApp" in getattr(ip, "config", {})
    except Exception:
        return False


def _get_pyplot() -> Any:
    if "MPLCONFIGDIR" not in os.environ:
        default_cfg = Path.home() / ".config" / "matplotlib"
        if not os.access(default_cfg if default_cfg.exists() else Path.home(), os.W_OK):
            mpl_tmp = Path(tempfile.gettempdir()) / "bq_ai_mplconfig"
            mpl_tmp.mkdir(parents=True, exist_ok=True)
            os.environ["MPLCONFIGDIR"] = str(mpl_tmp)

    import matplotlib

    if not _in_interactive_ipython_kernel():
        matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt

    return plt


def configure_plot_style(*, dpi: int = DEFAULT_DPI) -> None:
    """Apply clean, compact Matplotlib defaults (`dpi=100`) without X11 dependencies."""
    capped_dpi = min(int(dpi), DEFAULT_DPI) if dpi > 0 else DEFAULT_DPI
    plt = _get_pyplot()
    plt.rcParams.update(
        {
            "figure.dpi": capped_dpi,
            "savefig.dpi": capped_dpi,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 10.0,
        }
    )


def save_figure(
    fig: Any,
    output_path: str | Path,
    *,
    dpi: int = DEFAULT_DPI,
    close: bool = True,
) -> Path:
    """Save `fig` to `output_path` at `dpi` (default `100`) and optionally close it."""
    plt = _get_pyplot()
    dest = Path(output_path).expanduser().resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    effective_dpi = min(int(dpi), DEFAULT_DPI) if dpi > 0 else DEFAULT_DPI
    fig.savefig(dest, dpi=effective_dpi, bbox_inches="tight")
    if close:
        plt.close(fig)
    return dest


def plot_metric_comparison(
    labels: Sequence[str],
    values: Sequence[float],
    *,
    title: str,
    ylabel: str,
    output_path: str | Path | None = None,
    color: str = "#1a73e8",
    dpi: int = DEFAULT_DPI,
) -> Any:
    """Render a compact bar chart over pre-aggregated model or latency metrics."""
    if len(labels) != len(values):
        raise ValueError("`labels` and `values` must have identical length.")
    configure_plot_style(dpi=dpi)
    plt = _get_pyplot()
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=min(int(dpi), DEFAULT_DPI))
    bars = ax.bar(list(labels), [float(v) for v in values], color=color, width=0.55)
    ax.set_title(title, fontweight="bold", pad=10)
    ax.set_ylabel(ylabel)
    for bar, val in zip(bars, values, strict=True):
        ax.annotate(
            f"{val:.3g}",
            xy=(bar.get_x() + bar.get_width() / 2.0, bar.get_height()),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    fig.tight_layout()
    if output_path is not None:
        save_figure(fig, output_path, dpi=dpi, close=not _in_interactive_ipython_kernel())
    elif not _in_interactive_ipython_kernel():
        plt.close(fig)
    return fig


def plot_forecast_band(
    timestamps: Sequence[Any],
    actual: Sequence[float | None] | None = None,
    forecast: Sequence[float | None] | None = None,
    lower: Sequence[float | None] | None = None,
    upper: Sequence[float | None] | None = None,
    *,
    title: str = "Forecast with Prediction Interval",
    xlabel: str = "Timestamp",
    ylabel: str = "Value",
    output_path: str | Path | None = None,
    dpi: int = DEFAULT_DPI,
) -> Any:
    """Render a compact time-series forecast line with optional confidence band."""
    if not timestamps:
        raise ValueError("`timestamps` must be non-empty.")
    n = len(timestamps)
    for name, seq in (
        ("actual", actual),
        ("forecast", forecast),
        ("lower", lower),
        ("upper", upper),
    ):
        if seq is not None and len(seq) != n:
            raise ValueError(f"`{name}` length ({len(seq)}) must match `timestamps` ({n}).")

    configure_plot_style(dpi=dpi)
    plt = _get_pyplot()
    fig, ax = plt.subplots(figsize=(8.0, 4.0), dpi=min(int(dpi), DEFAULT_DPI))
    x_vals = list(timestamps)

    if actual is not None:
        ax.plot(x_vals, list(actual), label="Actual", color="#202124", linewidth=1.8)
    if forecast is not None:
        ax.plot(
            x_vals,
            list(forecast),
            label="Forecast",
            color="#1a73e8",
            linestyle="--",
            linewidth=2.0,
        )
    if lower is not None and upper is not None:
        low_clean = [float(v) if v is not None else float("nan") for v in lower]
        high_clean = [float(v) if v is not None else float("nan") for v in upper]
        ax.fill_between(
            x_vals,
            low_clean,
            high_clean,
            color="#1a73e8",
            alpha=0.18,
            label="Prediction Interval",
        )

    ax.set_title(title, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if any(seq is not None for seq in (actual, forecast, lower, upper)):
        ax.legend(frameon=False, loc="best")
    fig.autofmt_xdate()
    fig.tight_layout()

    if output_path is not None:
        save_figure(fig, output_path, dpi=dpi, close=not _in_interactive_ipython_kernel())
    elif not _in_interactive_ipython_kernel():
        plt.close(fig)
    return fig


__all__ = [
    "DEFAULT_DPI",
    "configure_plot_style",
    "plot_forecast_band",
    "plot_metric_comparison",
    "save_figure",
]
