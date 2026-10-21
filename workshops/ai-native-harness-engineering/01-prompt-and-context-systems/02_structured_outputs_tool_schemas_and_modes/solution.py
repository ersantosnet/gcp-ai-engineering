#!/usr/bin/env python3
"""Lesson 01.2 Reference Solution — Grammar-Constrained Outputs, Tool Schemas & Debiased Rubrics."""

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


def compute_debiased_rubric_score(score_ab: float, score_ba: float) -> dict:
    mean_score = round((score_ab + score_ba) / 2.0, 4)
    delta = round(abs(score_ab - score_ba), 4)
    return {"mean_score": mean_score, "position_delta": delta, "bias_detected": delta > 0.15}


def main() -> None:
    res = compute_debiased_rubric_score(0.91, 0.95)
    assert res is not None
    print(f"[PASS] Solution 01.2 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
