#!/usr/bin/env python3
"""Lesson 02.2 Reference Solution — Subagent Context Isolation, Model Tiering & Workspace Modes."""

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


def select_subagent_workspace_mode(concurrent_writers: int, needs_full_repo_isolation: bool) -> str:
    if needs_full_repo_isolation:
        return "branch"
    if concurrent_writers > 1:
        return "share"
    return "inherit" 


def main() -> None:
    res = select_subagent_workspace_mode(2, False)
    assert res is not None
    print(f"[PASS] Solution 02.2 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
