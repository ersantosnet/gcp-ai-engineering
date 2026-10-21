#!/usr/bin/env python3
"""Lesson 01.2 Exercise — Grammar-Constrained Outputs, Tool Schemas & Debiased Rubrics."""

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


def compute_debiased_rubric_score(score_ab: float, score_ba: float) -> dict:
    """TODO: Compute position-debiased rubric score and detect position bias > 0.15."""
    raise NotImplementedError("TODO: Average score_ab and score_ba and flag bias_detected.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    compute_debiased_rubric_score(0.91, 0.95)


if __name__ == "__main__":
    main()
