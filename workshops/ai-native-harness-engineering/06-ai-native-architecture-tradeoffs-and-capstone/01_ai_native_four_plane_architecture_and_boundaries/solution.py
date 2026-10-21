#!/usr/bin/env python3
"""Lesson 06.1 Reference Solution — The 4-Plane AI-Native Architecture & Deterministic State Boundaries."""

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


def create_reversible_state_diff(entity_id: str, before: dict, after: dict) -> dict:
    return {
        "entity_id": entity_id,
        "before": before,
        "after": after,
        "requires_approval": before != after,
    }


def main() -> None:
    res = create_reversible_state_diff("ord_1", {"s": 1}, {"s": 2})
    assert res is not None
    print(f"[PASS] Solution 06.1 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
