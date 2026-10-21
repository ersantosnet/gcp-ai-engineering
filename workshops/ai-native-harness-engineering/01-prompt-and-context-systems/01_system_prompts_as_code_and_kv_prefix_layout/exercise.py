#!/usr/bin/env python3
"""Lesson 01.1 Exercise — System Prompts as Code & 64-Token KV Prefix Cache Layout."""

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


def evaluate_kv_prefix_alignment(static_prefix: str, turns: list[str]) -> dict:
    """TODO: Return {'broken_hit_rate': ..., 'aligned_hit_rate': ..., 'speedup_ratio': ...}."""
    raise NotImplementedError("TODO: Call simulate_prefix_cache_turns for both layouts and compute speedup_ratio.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    evaluate_kv_prefix_alignment("word " * 256, ["t1", "t2", "t3", "t4"])


if __name__ == "__main__":
    main()
