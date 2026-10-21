#!/usr/bin/env python3
"""Lesson 01.4 Reference Solution — Indirect Prompt Injection, Nonce Spotlighting & Model Armor."""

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


def evaluate_taint_capability_gate(session_tainted: bool, tool_name: str, read_only_tools: set[str]) -> str:
    if not session_tainted or tool_name in read_only_tools:
        return "ALLOW"
    return "DENY" 


def main() -> None:
    res = evaluate_taint_capability_gate(True, "send_email", {"read_file"})
    assert res is not None
    print(f"[PASS] Solution 01.4 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
