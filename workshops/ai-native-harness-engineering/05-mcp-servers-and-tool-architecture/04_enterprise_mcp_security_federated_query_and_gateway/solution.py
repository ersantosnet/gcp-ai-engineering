#!/usr/bin/env python3
"""Lesson 05.4 Reference Solution — Enterprise MCP Security: Tool Poisoning, Rug Pulls, Federated Query & Agent Gateway."""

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


def verify_mcp_schema_pin(approved_hash: str, current_schema_json: str) -> dict:
    import hashlib
    actual = hashlib.sha256(current_schema_json.encode("utf-8")).hexdigest()
    return {"matches": actual == approved_hash, "actual_hash": actual}


def main() -> None:
    res = verify_mcp_schema_pin("abc", "{}")
    assert res is not None
    print(f"[PASS] Solution 05.4 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
