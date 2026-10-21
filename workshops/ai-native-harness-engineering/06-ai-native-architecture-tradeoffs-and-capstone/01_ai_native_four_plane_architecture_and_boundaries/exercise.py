#!/usr/bin/env python3
"""Lesson 06.1 Exercise — The 4-Plane AI-Native Architecture & Deterministic State Boundaries."""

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


def create_reversible_state_diff(entity_id: str, before: dict, after: dict) -> dict:
    """TODO: Create an AI-Native reversible state mutation diff envelope."""
    raise NotImplementedError("TODO: Return dict with entity_id, before, after, and requires_approval.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    create_reversible_state_diff("ord_1", {"s": 1}, {"s": 2})


if __name__ == "__main__":
    main()
