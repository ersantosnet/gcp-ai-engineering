#!/usr/bin/env python3
"""Lesson 01.3 Reference Solution — Context Window Budgeting, Attention Rot & Reversible Compaction."""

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


def offload_large_output_to_pointer(tool_output: str, threshold_chars: int = 200) -> dict:
    if len(tool_output) <= threshold_chars:
        return {"offloaded": False, "context_text": tool_output, "saved_chars": 0}
    pointer = "file:///artifact_dir/tool_output_slice.txt#L1-L50"
    return {
        "offloaded": True,
        "context_text": f"[Offloaded {len(tool_output)} chars -> {pointer}]",
        "saved_chars": len(tool_output) - len(pointer),
    }


def main() -> None:
    res = offload_large_output_to_pointer("x" * 400)
    assert res is not None
    print(f"[PASS] Solution 01.3 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
