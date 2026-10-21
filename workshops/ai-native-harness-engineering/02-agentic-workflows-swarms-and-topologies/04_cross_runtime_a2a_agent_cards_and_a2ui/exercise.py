#!/usr/bin/env python3
"""Lesson 02.4 Exercise — Cross-Runtime A2A (`AgentCard` + SPIFFE) & Declarative `A2UI (v0.8/v0.9)`."""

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


def build_a2ui_approval_card(title: str, score: int) -> dict:
    """TODO: Return an A2UI v0.9 MaterialCard payload with title and score."""
    raise NotImplementedError("TODO: Construct A2UI v0.9 dictionary.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    build_a2ui_approval_card("ADR Card", 95)


if __name__ == "__main__":
    main()
