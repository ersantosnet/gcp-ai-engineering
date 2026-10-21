#!/usr/bin/env python3
"""Lesson 03.4 Exercise — Governing Skills & Tainted-Context Defense (`DRY_RUN` -> `DENY` Policy Engine)."""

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


def evaluate_skill_load_policy(session_tainted: bool, mode: str = "DENY") -> str:
    """TODO: Return 'ALLOW', 'AUDIT_WOULD_DENY' (if mode=='DRY_RUN'), or 'DENY'."""
    raise NotImplementedError("TODO: Implement Policy Engine DRY_RUN vs DENY logic.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    evaluate_skill_load_policy(True, "DRY_RUN")


if __name__ == "__main__":
    main()
