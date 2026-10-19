"""Latency, token and cost meters (cost numbers are only as good as the prices you pass in)."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

import numpy as np

__all__ = ["CostModel", "LatencyMeter", "TokenMeter", "approx_tokens", "measure_latency"]


@dataclass
class LatencyMeter:
    """Collect wall-clock samples and report percentiles in milliseconds.

    >>> meter = LatencyMeter("router")
    >>> with meter.time():
    ...     predict(x)
    >>> meter.summary()["p95_ms"]
    """

    name: str = "latency"
    samples_s: list[float] = field(default_factory=list)

    @contextmanager
    def time(self) -> Iterator[None]:
        start = time.perf_counter()
        try:
            yield
        finally:
            self.samples_s.append(time.perf_counter() - start)

    def add(self, seconds: float) -> None:
        self.samples_s.append(float(seconds))

    def percentile(self, q: float) -> float:
        """The ``q``-th percentile in milliseconds."""
        if not self.samples_s:
            raise ValueError("no samples recorded")
        return float(np.percentile(np.asarray(self.samples_s) * 1000.0, q))

    def summary(self) -> dict[str, float]:
        arr = np.asarray(self.samples_s) * 1000.0
        if arr.size == 0:
            return {"n": 0}
        return {
            "n": int(arr.size),
            "mean_ms": float(arr.mean()),
            "p50_ms": float(np.percentile(arr, 50)),
            "p95_ms": float(np.percentile(arr, 95)),
            "p99_ms": float(np.percentile(arr, 99)),
            "max_ms": float(arr.max()),
        }

    def __str__(self) -> str:
        s = self.summary()
        if not s.get("n"):
            return f"{self.name}: no samples"
        return f"{self.name}: n={s['n']}  p50={s['p50_ms']:.2f} ms  p95={s['p95_ms']:.2f} ms  max={s['max_ms']:.2f} ms"


def measure_latency(fn: Callable[..., Any], *args: Any, repeats: int = 50, warmup: int = 5, name: str | None = None, **kwargs: Any) -> LatencyMeter:
    """Call ``fn(*args, **kwargs)`` ``warmup + repeats`` times and return a :class:`LatencyMeter`."""
    meter = LatencyMeter(name or getattr(fn, "__name__", "fn"))
    for _ in range(warmup):
        fn(*args, **kwargs)
    for _ in range(repeats):
        with meter.time():
            fn(*args, **kwargs)
    return meter


def approx_tokens(text: str) -> int:
    """Rough English token estimate (~4 characters per token). Use a real tokenizer for decisions."""
    return max(1, round(len(text) / 4))


@dataclass(frozen=True)
class CostModel:
    """Per-million-token prices. **Pass current prices** — the curriculum never hard-codes live pricing.

    ``cached_input_per_million`` defaults to the full input price when not given.
    """

    input_per_million: float
    output_per_million: float
    cached_input_per_million: float | None = None
    name: str = "illustrative prices"

    def cost(self, input_tokens: int, output_tokens: int, cached_input_tokens: int = 0) -> float:
        cached_price = self.input_per_million if self.cached_input_per_million is None else self.cached_input_per_million
        fresh = max(0, input_tokens - cached_input_tokens)
        return (fresh * self.input_per_million + cached_input_tokens * cached_price + output_tokens * self.output_per_million) / 1e6


@dataclass
class TokenMeter:
    """Accumulate token usage across calls (``add`` accepts numbers or any object with token fields)."""

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0

    def add(self, response: Any = None, *, input_tokens: int = 0, output_tokens: int = 0, cached_input_tokens: int = 0) -> None:
        if response is not None:
            input_tokens = int(getattr(response, "input_tokens", 0) or 0)
            output_tokens = int(getattr(response, "output_tokens", 0) or 0)
            cached_input_tokens = int(getattr(response, "cached_input_tokens", 0) or 0)
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cached_input_tokens += cached_input_tokens

    def cost(self, prices: CostModel) -> float:
        return prices.cost(self.input_tokens, self.output_tokens, self.cached_input_tokens)

    def __str__(self) -> str:
        return (f"{self.calls} calls · {self.input_tokens:,} input tokens "
                f"({self.cached_input_tokens:,} cached) · {self.output_tokens:,} output tokens")
