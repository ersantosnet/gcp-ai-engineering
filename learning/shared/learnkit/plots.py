"""Consistent, colorblind-safe, headless-safe plotting helpers."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping, Sequence

import matplotlib

__all__ = [
    "PALETTE",
    "in_notebook",
    "plot_curves",
    "set_style",
    "small_multiples",
    "use_headless_backend_if_needed",
]

# Okabe–Ito palette: distinguishable for the common forms of color blindness.
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]


def in_notebook() -> bool:
    """True inside a Jupyter/IPython kernel (inline figures available)."""
    return "ipykernel" in sys.modules


def use_headless_backend_if_needed() -> None:
    """Use the non-interactive ``Agg`` backend outside notebooks so scripts never block (rule 04).

    Set ``LEARNKIT_INTERACTIVE_PLOTS=1`` to keep an interactive backend in a local script.
    """
    if not in_notebook() and os.environ.get("LEARNKIT_INTERACTIVE_PLOTS") != "1":
        matplotlib.use("Agg")


def set_style() -> None:
    """Readable defaults: palette, grid, sizes and a modest DPI that keeps notebooks small."""
    import matplotlib.pyplot as plt
    from cycler import cycler

    plt.rcParams.update({
        "figure.figsize": (7.0, 4.0),
        "figure.dpi": 90,
        "savefig.dpi": 90,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlesize": 12,
        "axes.labelsize": 11,
        "legend.frameon": False,
        "axes.prop_cycle": cycler(color=PALETTE),
        "figure.constrained_layout.use": True,
    })


def small_multiples(n: int, *, ncols: int = 3, size: tuple[float, float] = (3.2, 2.6), sharex: bool = False, sharey: bool = False):
    """``fig, axes`` for ``n`` panels laid out in ``ncols`` columns (unused axes hidden)."""
    import matplotlib.pyplot as plt

    nrows = (n + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(size[0] * ncols, size[1] * nrows), sharex=sharex, sharey=sharey, squeeze=False)
    flat = axes.ravel()
    for ax in flat[n:]:
        ax.set_visible(False)
    return fig, flat[:n]


def plot_curves(
    curves: Mapping[str, Sequence[float]],
    *,
    ax=None,
    xlabel: str = "step",
    ylabel: str = "loss",
    title: str | None = None,
    logy: bool = False,
    smooth: int = 1,
    transform: Callable[[Sequence[float]], Sequence[float]] | None = None,
):
    """Plot several named curves (e.g. train/validation loss) with optional moving-average smoothing."""
    import matplotlib.pyplot as plt
    import numpy as np

    if ax is None:
        _, ax = plt.subplots()
    for name, values in curves.items():
        y = np.asarray(transform(values) if transform else values, dtype=float)
        if smooth > 1 and len(y) >= smooth:
            kernel = np.ones(smooth) / smooth
            y = np.convolve(y, kernel, mode="valid")
        ax.plot(np.arange(len(y)), y, label=name)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if logy:
        ax.set_yscale("log")
    if title:
        ax.set_title(title)
    ax.legend()
    return ax
