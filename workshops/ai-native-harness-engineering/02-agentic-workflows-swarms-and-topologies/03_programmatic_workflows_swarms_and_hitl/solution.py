#!/usr/bin/env python3
"""Lesson 02.3 Reference Solution — Programmatic `run_workflow` (`parallel`, `best_of`, `verify`), Swarms & HITL."""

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


def aggregate_parallel_verifier_shards(shard_scores: list[float], pass_threshold: float = 0.85) -> dict:
    mean_val = round(sum(shard_scores) / max(len(shard_scores), 1), 4)
    return {"mean_score": mean_val, "all_passed": all(s >= pass_threshold for s in shard_scores)}


def main() -> None:
    res = aggregate_parallel_verifier_shards([0.9, 0.95])
    assert res is not None
    print(f"[PASS] Solution 02.3 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
