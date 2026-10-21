#!/usr/bin/env python3
"""Lesson 01.3 Demo — Context Window Budgeting, Attention Rot & Reversible Compaction."""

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
    raw_turn_tokens = [1800, 2400, 3100, 4200, 5600, 6800]
    raw_total = sum(raw_turn_tokens)
    compacted_summary_tokens = 950
    artifact_pointer_tokens = 65 * len(raw_turn_tokens)
    result = {
        "raw_history_tokens": raw_total,
        "compacted_summary_tokens": compacted_summary_tokens,
        "reversible_artifact_pointer_tokens": artifact_pointer_tokens,
        "pointer_savings_pct": round((1.0 - artifact_pointer_tokens / raw_total) * 100.0, 2),
    }
    assert result["pointer_savings_pct"] > 90.0
    return result


def main() -> None:
    args = parse_cli_flags("01.3 — Context Window Budgeting, Attention Rot & Reversible Compaction")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 01.3 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
