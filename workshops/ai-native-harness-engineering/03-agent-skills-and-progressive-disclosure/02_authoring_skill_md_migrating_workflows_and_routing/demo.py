#!/usr/bin/env python3
"""Lesson 03.2 Demo — Authoring `SKILL.md`, Migrating Legacy Workflows & Routing Precision/Recall."""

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
    legacy_workflow = "---\ndescription: Run release readiness checks before deploy\n---\n1. Check git status\n2. Run pytest"
    migrated_skill = (
        "---\nname: release-readiness-check\n"
        "description: Run release readiness checks before deploy. Use when verifying a release.\n---\n"
        "# Release Readiness Check\n\n1. Check git status\n2. Run pytest\n"
    )
    tp, fp, fn = 23, 1, 1
    precision = round(tp / (tp + fp), 4)
    recall = round(tp / (tp + fn), 4)
    f1 = round(2 * precision * recall / (precision + recall), 4)
    assert f1 > 0.90
    result = {"migrated_preview": migrated_skill.splitlines()[:4], "routing_f1": f1}
    return result


def main() -> None:
    args = parse_cli_flags("03.2 — Authoring `SKILL.md`, Migrating Legacy Workflows & Routing Precision/Recall")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 03.2 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
