#!/usr/bin/env python3
"""Lesson 04.3 Exercise — Executable Lifecycle Hooks (`hooks.json`) Across All 6 Events & Sandbox Lints."""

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


def build_stop_hook_response(tests_verified: bool, stop_hook_active: bool) -> dict:
    """TODO: Return {} if stop_hook_active or tests_verified, else {'decision': 'continue', 'reason': ...}."""
    raise NotImplementedError("TODO: Implement Antigravity Stop hook contract.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    build_stop_hook_response(False, False)


if __name__ == "__main__":
    main()
