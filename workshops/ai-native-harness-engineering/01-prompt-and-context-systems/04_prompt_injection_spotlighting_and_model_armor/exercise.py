#!/usr/bin/env python3
"""Lesson 01.4 Exercise — Indirect Prompt Injection, Nonce Spotlighting & Model Armor."""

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


def evaluate_taint_capability_gate(session_tainted: bool, tool_name: str, read_only_tools: set[str]) -> str:
    """TODO: Return 'ALLOW' if untainted or tool_name in read_only_tools, else 'DENY'."""
    raise NotImplementedError("TODO: Implement CaMeL capability taint gate.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    evaluate_taint_capability_gate(True, "send_email", {"read_file"})


if __name__ == "__main__":
    main()
