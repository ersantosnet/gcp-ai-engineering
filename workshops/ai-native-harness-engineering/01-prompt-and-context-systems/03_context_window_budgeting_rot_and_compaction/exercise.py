#!/usr/bin/env python3
"""Lesson 01.3 Exercise — Context Window Budgeting, Attention Rot & Reversible Compaction."""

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


def offload_large_output_to_pointer(tool_output: str, threshold_chars: int = 200) -> dict:
    """TODO: Offload outputs exceeding threshold_chars to an artifact URI pointer."""
    raise NotImplementedError("TODO: Return pointer metadata when len(tool_output) > threshold_chars.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    offload_large_output_to_pointer("x" * 400)


if __name__ == "__main__":
    main()
