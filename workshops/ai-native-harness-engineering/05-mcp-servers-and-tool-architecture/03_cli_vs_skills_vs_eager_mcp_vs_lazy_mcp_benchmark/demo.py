#!/usr/bin/env python3
"""Lesson 05.3 Demo — 4-Way Benchmark: Sandboxed CLI vs. `SKILL.md` vs. Eager MCP vs. Lazy MCP."""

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
    rows = benchmark_cli_skills_mcp()
    eager_mcp = next(r for r in rows if "Eager MCP" in r["paradigm"])
    lazy_mcp = next(r for r in rows if "Lazy On-Demand MCP" in r["paradigm"])
    assert lazy_mcp["startup_schema_tokens"] < eager_mcp["startup_schema_tokens"] * 0.05
    result = {"benchmark_rows": rows}
    return result


def main() -> None:
    args = parse_cli_flags("05.3 — 4-Way Benchmark: Sandboxed CLI vs. `SKILL.md` vs. Eager MCP vs. Lazy MCP")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 05.3 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
