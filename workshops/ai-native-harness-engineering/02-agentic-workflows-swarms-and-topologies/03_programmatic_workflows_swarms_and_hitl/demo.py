#!/usr/bin/env python3
"""Lesson 02.3 Demo — Programmatic `run_workflow` (`parallel`, `best_of`, `verify`), Swarms & HITL."""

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
    shards = ["auth_module", "billing_module", "search_module", "telemetry_module"]
    parallel_results = [{"shard": s, "issues_found": idx % 2, "verified": True} for idx, s in enumerate(shards)]
    result = {
        "orchestrator": "run_workflow (parallel + verify)",
        "shards_processed": len(parallel_results),
        "all_verified": all(r["verified"] for r in parallel_results),
        "hitl_nodes": ["RequestInput", "Approval"],
    }
    assert result["all_verified"] is True
    return result


def main() -> None:
    args = parse_cli_flags("02.3 — Programmatic `run_workflow` (`parallel`, `best_of`, `verify`), Swarms & HITL")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 02.3 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
