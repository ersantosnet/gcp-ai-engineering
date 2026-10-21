#!/usr/bin/env python3
"""Lesson 02.1 Demo — Deterministic DAG Workflows vs. Autonomous ReAct Agents ($p^k$ Law)."""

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
    comp = simulate_workflow_vs_agent(steps=8)
    assert comp["adk_dag_workflow"]["pass_rate"] > comp["unverified_react_agent"]["pass_rate"]
    assert comp["harnessed_agent_with_sensors"]["pass_rate"] > 0.98
    result = comp
    return result


def main() -> None:
    args = parse_cli_flags("02.1 — Deterministic DAG Workflows vs. Autonomous ReAct Agents ($p^k$ Law)")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 02.1 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
