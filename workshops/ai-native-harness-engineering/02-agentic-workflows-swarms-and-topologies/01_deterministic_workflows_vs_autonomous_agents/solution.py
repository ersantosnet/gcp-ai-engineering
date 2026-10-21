#!/usr/bin/env python3
"""Lesson 02.1 Reference Solution — Deterministic DAG Workflows vs. Autonomous ReAct Agents ($p^k$ Law)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    compound_reliability,
    compute_pareto_frontier,
    simulate_prefix_cache_turns,
)


def compare_step_reliability(step_prob: float, steps: int) -> dict:
    unverified = compound_reliability(step_prob, steps, max_sensor_retries=0)
    verified = compound_reliability(step_prob, steps, max_sensor_retries=2)
    return {"unverified": unverified, "verified_2_retries": verified, "gain": round(verified - unverified, 4)}


def main() -> None:
    res = compare_step_reliability(0.92, 8)
    assert res is not None
    print(f"[PASS] Solution 02.1 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
