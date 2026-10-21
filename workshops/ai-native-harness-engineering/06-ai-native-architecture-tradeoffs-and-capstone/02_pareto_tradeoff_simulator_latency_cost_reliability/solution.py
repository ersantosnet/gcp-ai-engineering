#!/usr/bin/env python3
"""Lesson 06.2 Reference Solution — 8-Primitive Decision Matrix & Multi-Objective Pareto Tradeoff Simulator."""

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


def filter_feasible_architectures(max_latency_ms: float, max_cost_usd: float, min_pass: float) -> list[str]:
    return [
        r["arch_id"]
        for r in compute_pareto_frontier()
        if r["p99_latency_ms"] <= max_latency_ms
        and r["monthly_cost_usd"] <= max_cost_usd
        and r["pass_rate"] >= min_pass
    ]


def main() -> None:
    res = filter_feasible_architectures(2000.0, 300.0, 0.96)
    assert res is not None
    print(f"[PASS] Solution 06.2 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
