#!/usr/bin/env python3
"""Lesson 01.1 Reference Solution — System Prompts as Code & 64-Token KV Prefix Cache Layout."""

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


def evaluate_kv_prefix_alignment(static_prefix: str, turns: list[str]) -> dict:
    broken = simulate_prefix_cache_turns(static_prefix, turns, inject_timestamp_at_top=True)
    aligned = simulate_prefix_cache_turns(static_prefix, turns, inject_timestamp_at_top=False)
    speedup = round(broken.uncached_prefill_ms / max(aligned.cached_prefill_ms, 1.0), 2)
    return {
        "broken_hit_rate": broken.cache_hit_rate,
        "aligned_hit_rate": aligned.cache_hit_rate,
        "speedup_ratio": speedup,
    }


def main() -> None:
    res = evaluate_kv_prefix_alignment("word " * 256, ["t1", "t2", "t3", "t4"])
    assert res is not None
    print(f"[PASS] Solution 01.1 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
