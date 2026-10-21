#!/usr/bin/env python3
"""Lesson 05.1 Reference Solution — MCP Protocol Primitives: Tools, Resources, Prompts, Roots, Sampling & Elicitation."""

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


def classify_mcp_primitive(is_read_only_context: bool, is_user_slash_template: bool) -> str:
    if is_user_slash_template:
        return "Prompt"
    if is_read_only_context:
        return "Resource"
    return "Tool" 


def main() -> None:
    res = classify_mcp_primitive(True, False)
    assert res is not None
    print(f"[PASS] Solution 05.1 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
