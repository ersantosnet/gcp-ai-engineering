#!/usr/bin/env python3
"""Lesson 03.4 — Quotas, Retry Backoff (`429`/`503`), & Token FinOps Calculator (`2M Free + $0.10/1M`) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `estimate_finops_and_verify_retry()` to calculate monthly Model Armor cost for a given token volume and recover from 2 transient `429 ResourceExhausted` errors.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def estimate_finops_and_verify_retry() -> Dict[str, object]:
    """TODO: Implement `estimate_finops_and_verify_retry` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement estimate_finops_and_verify_retry() in 03_04_quotas_retry_backoff_and_finops/exercise.py")


if __name__ == "__main__":
    print(estimate_finops_and_verify_retry())
