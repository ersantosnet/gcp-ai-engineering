#!/usr/bin/env python3
"""Deterministic MCP schema token auditor for `mcp-schema-slimmer` skill."""

from __future__ import annotations

import argparse
import json


def audit_mcp_catalog(num_tools: int = 40, avg_tokens_per_tool: int = 810) -> dict:
    eager_tokens = num_tools * avg_tokens_per_tool
    lazy_index_tokens = num_tools * 16
    lazy_single_call_tokens = lazy_index_tokens + 210
    savings_pct = round((1.0 - (lazy_single_call_tokens / max(eager_tokens, 1))) * 100.0, 2)
    return {
        "skill": "mcp-schema-slimmer",
        "num_tools": num_tools,
        "eager_startup_tokens": eager_tokens,
        "lazy_startup_tokens": lazy_index_tokens,
        "lazy_active_turn_tokens": lazy_single_call_tokens,
        "token_savings_percent": savings_pct,
        "recommendation": "Switch to lazy call_mcp_tool" if num_tools > 8 else "Eager loading acceptable",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit MCP tool schema token footprint.")
    parser.add_argument("--num-tools", type=int, default=40)
    args = parser.parse_args()
    print(json.dumps(audit_mcp_catalog(num_tools=args.num_tools), indent=2))


if __name__ == "__main__":
    main()
