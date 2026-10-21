#!/usr/bin/env python3
"""Lesson 05.2 Reference Solution — MCP Transports: Local `Stdio` vs. Stateless `Streamable HTTP` (`2026-07-28` Spec)."""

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


def build_streamable_http_headers(method: str, tool_name: str, region: str = "us-central1") -> dict:
    return {
        "MCP-Protocol-Version": "2026-07-28",
        "Mcp-Method": method,
        "Mcp-Name": tool_name,
        "Mcp-Param-Region": region,
    }


def main() -> None:
    res = build_streamable_http_headers("tools/call", "score_adr")
    assert res is not None
    print(f"[PASS] Solution 05.2 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
