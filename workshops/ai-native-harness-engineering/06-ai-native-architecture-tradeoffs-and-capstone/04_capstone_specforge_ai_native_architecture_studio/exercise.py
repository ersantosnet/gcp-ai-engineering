#!/usr/bin/env python3
"""Lesson 06.4 Exercise — Capstone: SpecForge AI-Native Architecture Studio (`127.0.0.1:8088`)."""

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


def run_capstone_verification_gate() -> dict:
    """TODO: Execute the SpecForge Studio self-test and return the verification summary."""
    raise NotImplementedError("TODO: Import and call run_self_test() from app.server.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    run_capstone_verification_gate()


if __name__ == "__main__":
    main()
