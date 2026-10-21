#!/usr/bin/env python3
"""Lesson 05.1 Demo — MCP Protocol Primitives: Tools, Resources, Prompts, Roots, Sampling & Elicitation."""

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
    import subprocess, sys
    mcp_script = WORKSHOP_ROOT / "harness_pack" / "mcp_server" / "server.py"
    mcp_test = json.loads(subprocess.check_output([sys.executable, str(mcp_script), "--self-test"], text=True))
    assert mcp_test["server"] == "harness-architecture-mcp"
    result = mcp_test
    return result


def main() -> None:
    args = parse_cli_flags("05.1 — MCP Protocol Primitives: Tools, Resources, Prompts, Roots, Sampling & Elicitation")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 05.1 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
