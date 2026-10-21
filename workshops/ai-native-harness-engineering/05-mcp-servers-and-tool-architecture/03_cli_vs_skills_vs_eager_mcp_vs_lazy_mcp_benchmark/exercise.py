#!/usr/bin/env python3
"""Lesson 05.3 Exercise — 4-Way Benchmark: Sandboxed CLI vs. `SKILL.md` vs. Eager MCP vs. Lazy MCP."""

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


def select_tool_paradigm(needs_unix_pipes: bool, needs_cross_org_oauth: bool, is_domain_sop: bool) -> str:
    """TODO: Recommend 'sandboxed_cli', 'agent_skill', or 'lazy_mcp'."""
    raise NotImplementedError("TODO: Implement 4-way tool paradigm selector.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    select_tool_paradigm(True, False, False)


if __name__ == "__main__":
    main()
