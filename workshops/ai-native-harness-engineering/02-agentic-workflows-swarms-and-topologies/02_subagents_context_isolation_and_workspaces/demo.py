#!/usr/bin/env python3
"""Lesson 02.2 Demo — Subagent Context Isolation, Model Tiering & Workspace Modes."""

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
    monolithic_tokens = sum(4500 * turn for turn in range(1, 9))
    subagent_isolated_parent_tokens = 4500 + 3 * 450
    savings_pct = round((1.0 - subagent_isolated_parent_tokens / monolithic_tokens) * 100.0, 2)
    assert savings_pct > 80.0
    result = {
        "monolithic_8_turn_tokens": monolithic_tokens,
        "parent_with_3_subagents_tokens": subagent_isolated_parent_tokens,
        "parent_context_savings_pct": savings_pct,
        "enterprise_quotas": {"max_nodes": 100, "subagent_depth": 1, "max_subagents_per_root": 50},
    }
    return result


def main() -> None:
    args = parse_cli_flags("02.2 — Subagent Context Isolation, Model Tiering & Workspace Modes")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 02.2 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
