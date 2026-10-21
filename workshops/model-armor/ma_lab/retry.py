"""Exponential Backoff with Full Jitter for Model Armor Quotas & Transient Errors (`ma_lab.retry`)."""

from __future__ import annotations

import random
import time
from typing import Callable, Tuple, TypeVar

from google.api_core.exceptions import ResourceExhausted, ServiceUnavailable

T = TypeVar("T")


def call_with_backoff(
    fn: Callable[[], T],
    *,
    max_retries: int = 4,
    base_delay_sec: float = 0.05,
    max_delay_sec: float = 1.0,
    seed: int = 42,
) -> Tuple[T, int]:
    """Execute `fn()` with exponential backoff + jitter on `429 ResourceExhausted` or `503 ServiceUnavailable`.

    Returns `(result, attempts_used)`.
    """
    rng = random.Random(seed)
    attempt = 0
    while True:
        attempt += 1
        try:
            return fn(), attempt
        except (ResourceExhausted, ServiceUnavailable):
            if attempt > max_retries:
                raise
            cap = min(max_delay_sec, base_delay_sec * (2 ** (attempt - 1)))
            sleep_sec = rng.uniform(0.0, cap)
            time.sleep(sleep_sec)
