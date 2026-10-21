#!/usr/bin/env python3
"""Lesson 04.1 Exercise — Cybernetic Harness Engineering: Feed-Forward Guides & Feedback Sensors."""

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


def run_architectural_sensor(code_text: str) -> dict:
    """TODO: Detect prohibited global pip install or raw print() in stdio MCP servers."""
    raise NotImplementedError("TODO: Return {'passed': bool, 'remediation': str}.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    run_architectural_sensor("pip install foo")


if __name__ == "__main__":
    main()
