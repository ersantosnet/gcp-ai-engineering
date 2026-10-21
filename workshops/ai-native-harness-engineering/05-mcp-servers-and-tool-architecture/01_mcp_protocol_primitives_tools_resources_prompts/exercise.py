#!/usr/bin/env python3
"""Lesson 05.1 Exercise — MCP Protocol Primitives: Tools, Resources, Prompts, Roots, Sampling & Elicitation."""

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


def classify_mcp_primitive(is_read_only_context: bool, is_user_slash_template: bool) -> str:
    """TODO: Return 'Resource', 'Prompt', or 'Tool' according to MCP specification."""
    raise NotImplementedError("TODO: Classify capability into MCP Resource, Prompt, or Tool.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    classify_mcp_primitive(True, False)


if __name__ == "__main__":
    main()
