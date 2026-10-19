"""Small statistics helpers: bootstrap confidence intervals for metrics and model comparisons."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

__all__ = ["BootstrapResult", "bootstrap_ci", "paired_bootstrap"]


@dataclass(frozen=True)
class BootstrapResult:
    """A point estimate with a percentile-bootstrap confidence interval."""

    estimate: float
    low: float
    high: float
    confidence: float
    n_boot: int

    def __str__(self) -> str:
        pct = int(round(self.confidence * 100))
        return f"{self.estimate:.4f} ({pct}% CI {self.low:.4f} – {self.high:.4f})"

    @property
    def excludes_zero(self) -> bool:
        """True when the interval does not contain 0 (useful for differences)."""
        return self.low > 0 or self.high < 0


def bootstrap_ci(
    metric: Callable[..., float],
    *arrays: Sequence | np.ndarray,
    n_boot: int = 1000,
    confidence: float = 0.95,
    seed: int = 42,
) -> BootstrapResult:
    """Percentile bootstrap CI of ``metric(*arrays)`` by resampling rows with replacement.

    >>> from sklearn.metrics import accuracy_score
    >>> bootstrap_ci(accuracy_score, y_true, y_pred)  # doctest: +SKIP
    """
    arrs = [np.asarray(a) for a in arrays]
    n = len(arrs[0])
    if any(len(a) != n for a in arrs):
        raise ValueError("all arrays must have the same length")
    rng = np.random.default_rng(seed)
    stats = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        stats[i] = metric(*(a[idx] for a in arrs))
    alpha = (1 - confidence) / 2
    low, high = np.quantile(stats, [alpha, 1 - alpha])
    return BootstrapResult(float(metric(*arrs)), float(low), float(high), confidence, n_boot)


def paired_bootstrap(
    metric: Callable[[np.ndarray, np.ndarray], float],
    y_true: Sequence | np.ndarray,
    pred_a: Sequence | np.ndarray,
    pred_b: Sequence | np.ndarray,
    *,
    n_boot: int = 1000,
    confidence: float = 0.95,
    seed: int = 42,
) -> BootstrapResult:
    """CI of ``metric(y, pred_b) - metric(y, pred_a)`` on the *same* resampled rows.

    A positive estimate whose interval excludes zero means B beats A beyond resampling noise.
    """
    y = np.asarray(y_true)
    a = np.asarray(pred_a)
    b = np.asarray(pred_b)
    rng = np.random.default_rng(seed)
    n = len(y)
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        idx = rng.integers(0, n, n)
        diffs[i] = metric(y[idx], b[idx]) - metric(y[idx], a[idx])
    alpha = (1 - confidence) / 2
    low, high = np.quantile(diffs, [alpha, 1 - alpha])
    return BootstrapResult(float(metric(y, b) - metric(y, a)), float(low), float(high), confidence, n_boot)
