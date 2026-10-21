#!/usr/bin/env python3
"""Lesson 06.1 Demo — The 4-Plane AI-Native Architecture & Deterministic State Boundaries."""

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
    authoritative_db = {"order_101": {"status": "OPEN", "amount_usd": 240.0}}
    proposed_diff = {"entity": "order_101", "before": {"status": "OPEN"}, "after": {"status": "REFUND_PENDING"}}
    ranked = score_8_primitives(requires_hard_block=True, repeatable_sop=True)
    assert ranked[0]["id"] == "lifecycle_hook"
    result = {
        "authoritative_state": authoritative_db,
        "reversible_artifact_diff": proposed_diff,
        "top_two_primitives": [r["name"] for r in ranked[:2]],
    }
    return result


def main() -> None:
    args = parse_cli_flags("06.1 — The 4-Plane AI-Native Architecture & Deterministic State Boundaries")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 06.1 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
