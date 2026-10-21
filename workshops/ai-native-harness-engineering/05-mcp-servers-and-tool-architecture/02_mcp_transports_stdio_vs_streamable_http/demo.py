#!/usr/bin/env python3
"""Lesson 05.2 Demo — MCP Transports: Local `Stdio` vs. Stateless `Streamable HTTP` (`2026-07-28` Spec)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    EIGHT_PRIMITIVES,
    RuleEntry,
    benchmark_cli_skills_mcp,
    compound_reliability,
    compute_pareto_frontier,
    compute_skill_disclosure_tokens,
    discover_and_budget_rules,
    parse_cli_flags,
    recommend_architecture,
    score_8_primitives,
    simulate_prefix_cache_turns,
    simulate_workflow_vs_agent,
    validate_skill_archive,
    validate_skill_directory,
)


def run_demo() -> dict:
    mcp_cfg = json.loads((WORKSHOP_ROOT / "harness_pack" / "mcp_config.json").read_text(encoding="utf-8"))
    http_headers = mcp_cfg["mcpServers"]["harness-architecture-http"]["headers"]
    assert http_headers["MCP-Protocol-Version"] == "2026-07-28"
    result = {
        "configured_servers": list(mcp_cfg["mcpServers"].keys()),
        "streamable_http_headers": http_headers,
        "enterprise_max_mcp_servers_per_agent": 100,
    }
    return result


def main() -> None:
    args = parse_cli_flags("05.2 — MCP Transports: Local `Stdio` vs. Stateless `Streamable HTTP` (`2026-07-28` Spec)")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 05.2 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
