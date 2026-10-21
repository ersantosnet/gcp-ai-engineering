#!/usr/bin/env python3
"""Lesson 06.2 Exercise — 8-Primitive Decision Matrix & Multi-Objective Pareto Tradeoff Simulator."""

from __future__ import annotations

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
    """TODO: Return list of arch_id strings meeting all three SLA/FinOps constraints."""
    raise NotImplementedError("TODO: Filter compute_pareto_frontier() rows by constraints.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    filter_feasible_architectures(2000.0, 300.0, 0.96)


if __name__ == "__main__":
    main()
