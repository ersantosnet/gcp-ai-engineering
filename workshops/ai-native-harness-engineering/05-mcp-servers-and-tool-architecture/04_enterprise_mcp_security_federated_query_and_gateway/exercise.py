#!/usr/bin/env python3
"""Lesson 05.4 Exercise — Enterprise MCP Security: Tool Poisoning, Rug Pulls, Federated Query & Agent Gateway."""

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


def verify_mcp_schema_pin(approved_hash: str, current_schema_json: str) -> dict:
    """TODO: Verify SHA-256 hash of current_schema_json against approved_hash to block rug pulls."""
    raise NotImplementedError("TODO: Compute SHA-256 and compare against approved_hash.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    verify_mcp_schema_pin("abc", "{}")


if __name__ == "__main__":
    main()
