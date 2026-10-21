#!/usr/bin/env python3
"""Lesson 02.2 Exercise — Subagent Context Isolation, Model Tiering & Workspace Modes."""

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


def select_subagent_workspace_mode(concurrent_writers: int, needs_full_repo_isolation: bool) -> str:
    """TODO: Return 'branch', 'share', or 'inherit' based on concurrency & isolation needs."""
    raise NotImplementedError("TODO: Implement Antigravity subagent workspace mode selector.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    select_subagent_workspace_mode(2, False)


if __name__ == "__main__":
    main()
