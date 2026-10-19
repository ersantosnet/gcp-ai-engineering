"""Parity checks and "this should fail" helpers used by every 🔬 Verify and 💥 Break-it section."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable, Iterator
from typing import Any

import numpy as np

__all__ = [
    "assert_close",
    "assert_equal",
    "check",
    "expect_failure",
    "numerical_gradient",
    "relative_error",
]


def _fmt(x: float) -> str:
    return f"{x:.3e}" if x and (abs(x) < 1e-3 or abs(x) >= 1e4) else f"{x:.6g}"


def assert_close(actual: Any, expected: Any, *, rtol: float = 1e-7, atol: float = 0.0, name: str = "values") -> float:
    """``np.testing.assert_allclose`` with a friendly ✅ line; returns the max absolute difference.

    Works with NumPy arrays, Python scalars/lists and PyTorch tensors (moved to CPU NumPy).
    """
    a = _to_numpy(actual)
    e = _to_numpy(expected)
    np.testing.assert_allclose(a, e, rtol=rtol, atol=atol, err_msg=f"{name}: parity check failed")
    diff = np.abs(np.asarray(a, dtype=np.complex128 if np.iscomplexobj(a) else np.float64) - e)
    max_abs = float(np.max(diff)) if diff.size else 0.0
    print(f"✅ {name}: match (max |Δ| = {_fmt(max_abs)}, rtol={rtol:g}, atol={atol:g})")
    return max_abs


def assert_equal(actual: Any, expected: Any, *, name: str = "values") -> None:
    """Exact equality (arrays compared element-wise) with a ✅ line."""
    a = _to_numpy(actual)
    e = _to_numpy(expected)
    np.testing.assert_array_equal(a, e, err_msg=f"{name}: not identical")
    print(f"✅ {name}: identical ({a.size} element{'s' if a.size != 1 else ''})")


def check(condition: bool, message: str) -> None:
    """Assert ``condition`` and print ``✅ message`` (raise ``AssertionError(message)`` otherwise)."""
    if not condition:
        raise AssertionError(f"❌ {message}")
    print(f"✅ {message}")


@contextlib.contextmanager
def expect_failure(*exc_types: type[BaseException], match: str | None = None) -> Iterator[None]:
    """Run a block that is *supposed* to fail (💥 Break-it labs) and show what went wrong.

    >>> with expect_failure(ValueError, match="shapes"):
    ...     np.dot(np.ones(3), np.ones(4))

    The block must raise one of ``exc_types`` (default: any ``Exception``); if it does not,
    an ``AssertionError`` explains that the failure was expected. ``match`` is a regex that
    must appear in the error message.
    """
    expected = exc_types or (Exception,)
    try:
        yield
    except expected as err:  # type: ignore[misc]
        if match is not None and not re.search(match, str(err)):
            raise AssertionError(f"Expected an error matching {match!r}, got: {err!r}") from err
        print(f"💥 Expected failure caught → {type(err).__name__}: {err}")
        return
    names = ", ".join(t.__name__ for t in expected)
    raise AssertionError(f"This block was expected to fail with {names}, but it ran without error.")


def numerical_gradient(f: Callable[[np.ndarray], float], x: np.ndarray, *, eps: float = 1e-6) -> np.ndarray:
    """Central finite differences of a scalar function ``f`` at ``x`` (float64 recommended)."""
    x = np.asarray(x, dtype=np.float64)
    grad = np.zeros_like(x)
    it = np.nditer(x, flags=["multi_index"])
    for _ in it:
        idx = it.multi_index
        orig = x[idx]
        x[idx] = orig + eps
        f_plus = f(x)
        x[idx] = orig - eps
        f_minus = f(x)
        x[idx] = orig
        grad[idx] = (f_plus - f_minus) / (2 * eps)
    return grad


def relative_error(a: Any, b: Any, *, eps: float = 1e-12) -> float:
    """``max |a - b| / max(|a| + |b|, eps)`` — the usual gradient-check metric."""
    a_np = _to_numpy(a)
    b_np = _to_numpy(b)
    num = np.max(np.abs(a_np - b_np))
    den = max(float(np.max(np.abs(a_np) + np.abs(b_np))), eps)
    return float(num / den)


def _to_numpy(x: Any) -> np.ndarray:
    """Convert scalars, lists, NumPy arrays and torch tensors to NumPy (floats widened to float64)."""
    if hasattr(x, "detach") and hasattr(x, "cpu"):  # torch.Tensor, without importing torch
        x = x.detach().cpu()
        if str(getattr(x, "dtype", "")) == "torch.bfloat16":
            x = x.float()
        x = x.numpy()
    arr = np.asarray(x)
    if arr.dtype.kind == "f":
        return arr.astype(np.float64)
    if arr.dtype.kind == "c":
        return arr.astype(np.complex128)
    return arr
