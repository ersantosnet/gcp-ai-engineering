"""Headless-safe Matplotlib plotting helpers for Cloudtop CLI scripts and notebooks."""

from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any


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
            mpl_tmp = Path(tempfile.gettempdir()) / "spark_ml_mplconfig"
            mpl_tmp.mkdir(parents=True, exist_ok=True)
            os.environ["MPLCONFIGDIR"] = str(mpl_tmp)
    import matplotlib

    if not _in_interactive_ipython_kernel():
        matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt

    return plt


def configure_plot_style() -> None:
    """Apply crisp, publication-grade Matplotlib defaults without X11 dependencies."""
    plt = _get_pyplot()
    plt.rcParams.update({
        "figure.dpi": 130,
        "savefig.dpi": 160,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 10.5,
    })


def save_figure(
    fig: Any,
    output_path: str | Path,
    *,
    dpi: int = 160,
    close: bool = True,
) -> Path:
    """Save `fig` to `output_path` (creating parent folders) and optionally close it."""
    plt = _get_pyplot()
    dest = Path(output_path).expanduser().resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, dpi=dpi, bbox_inches="tight")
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
) -> Any:
    """Render a bar chart over pre-aggregated Spark summary metrics (never raw DataFrames)."""
    if len(labels) != len(values):
        raise ValueError("`labels` and `values` must have identical length.")
    configure_plot_style()
    plt = _get_pyplot()
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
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
        save_figure(fig, output_path, close=not _in_interactive_ipython_kernel())
    elif not _in_interactive_ipython_kernel():
        plt.close(fig)
    return fig
