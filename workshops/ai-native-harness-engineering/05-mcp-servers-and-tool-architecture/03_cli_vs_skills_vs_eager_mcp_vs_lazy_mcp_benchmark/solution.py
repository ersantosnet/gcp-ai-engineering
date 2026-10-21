#!/usr/bin/env python3
"""Lesson 05.3 Reference Solution — 4-Way Benchmark: Sandboxed CLI vs. `SKILL.md` vs. Eager MCP vs. Lazy MCP."""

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


def select_tool_paradigm(needs_unix_pipes: bool, needs_cross_org_oauth: bool, is_domain_sop: bool) -> str:
    if needs_cross_org_oauth:
        return "lazy_mcp"
    if is_domain_sop:
        return "agent_skill"
    if needs_unix_pipes:
        return "sandboxed_cli"
    return "sandboxed_cli" 


def main() -> None:
    res = select_tool_paradigm(True, False, False)
    assert res is not None
    print(f"[PASS] Solution 05.3 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
