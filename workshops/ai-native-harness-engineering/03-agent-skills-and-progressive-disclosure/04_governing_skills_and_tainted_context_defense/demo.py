#!/usr/bin/env python3
"""Lesson 03.4 Demo — Governing Skills & Tainted-Context Defense (`DRY_RUN` -> `DENY` Policy Engine)."""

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
    events = [
        {"turn": 1, "tainted": False, "tool": "load_skill", "skill": "architecture-adr-auditor"},
        {"turn": 2, "tainted": True, "tool": "load_skill", "skill": "release-readiness-gate"},
    ]
    dry_run_log = [
        {**e, "policy_decision": "AUDIT_WOULD_DENY" if e["tainted"] else "ALLOW"}
        for e in events
    ]
    enforced_log = [
        {**e, "policy_decision": "DENY" if e["tainted"] else "ALLOW"}
        for e in events
    ]
    assert enforced_log[1]["policy_decision"] == "DENY"
    result = {"dry_run_rollout": dry_run_log, "enforced_rollout": enforced_log}
    return result


def main() -> None:
    args = parse_cli_flags("03.4 — Governing Skills & Tainted-Context Defense (`DRY_RUN` -> `DENY` Policy Engine)")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 03.4 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
