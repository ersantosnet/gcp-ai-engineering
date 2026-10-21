#!/usr/bin/env python3
"""Lesson 02.1 Exercise — Deterministic DAG Workflows vs. Autonomous ReAct Agents ($p^k$ Law)."""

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


def compare_step_reliability(step_prob: float, steps: int) -> dict:
    """TODO: Compare r=0 vs r=2 sensor retries using compound_reliability."""
    raise NotImplementedError("TODO: Call compound_reliability for r=0 and r=2.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    compare_step_reliability(0.92, 8)


if __name__ == "__main__":
    main()
