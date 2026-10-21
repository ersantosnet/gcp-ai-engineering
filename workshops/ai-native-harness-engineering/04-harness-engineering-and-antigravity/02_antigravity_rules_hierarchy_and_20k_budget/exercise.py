#!/usr/bin/env python3
"""Lesson 04.2 Exercise — Antigravity 7-Level Rules Hierarchy, `24KB` Cap & `20,000`-Token Budget Engine."""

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


def simulate_rule_demotion(rule_token_sizes: list[int], budget: int = 20_000) -> dict:
    """TODO: Count how many always_on rules fit inline vs get demoted to 28-token pointers."""
    raise NotImplementedError("TODO: Implement 20,000-token rule budget accounting.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    simulate_rule_demotion([8000, 9000, 6000])


if __name__ == "__main__":
    main()
