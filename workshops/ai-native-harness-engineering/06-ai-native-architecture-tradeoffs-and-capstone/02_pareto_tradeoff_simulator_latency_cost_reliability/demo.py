#!/usr/bin/env python3
"""Lesson 06.2 Demo — 8-Primitive Decision Matrix & Multi-Objective Pareto Tradeoff Simulator."""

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
    frontier = compute_pareto_frontier()
    rec = recommend_architecture(max_p99_latency_ms=2000.0, max_monthly_cost_usd=300.0, min_pass_rate=0.96)
    assert rec["recommended"]["is_pareto_optimal"] is True
    result = {
        "pareto_optimal_architectures": [r["arch_id"] for r in frontier if r["is_pareto_optimal"]],
        "recommended": rec["recommended"],
    }
    return result


def main() -> None:
    args = parse_cli_flags("06.2 — 8-Primitive Decision Matrix & Multi-Objective Pareto Tradeoff Simulator")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 06.2 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
