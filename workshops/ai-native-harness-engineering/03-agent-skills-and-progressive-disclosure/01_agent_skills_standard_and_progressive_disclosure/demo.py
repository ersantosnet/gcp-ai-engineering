#!/usr/bin/env python3
"""Lesson 03.1 Demo — The Open `SKILL.md` Standard, Zip-Bomb Guards & 3-Tier Progressive Disclosure."""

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
    skills_dir = WORKSHOP_ROOT / "harness_pack" / "skills"
    reports = [validate_skill_directory(p).__dict__ for p in sorted(skills_dir.iterdir()) if p.is_dir()]
    archives = [validate_skill_archive(p) for p in sorted(skills_dir.iterdir()) if p.is_dir()]
    disclosure = compute_skill_disclosure_tokens(num_skills=40, active_skills_used=1)
    assert all(r["valid"] for r in reports)
    assert all(a["valid_archive"] for a in archives)
    result = {"validated_skills": len(reports), "disclosure_savings": disclosure}
    return result


def main() -> None:
    args = parse_cli_flags("03.1 — The Open `SKILL.md` Standard, Zip-Bomb Guards & 3-Tier Progressive Disclosure")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 03.1 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
