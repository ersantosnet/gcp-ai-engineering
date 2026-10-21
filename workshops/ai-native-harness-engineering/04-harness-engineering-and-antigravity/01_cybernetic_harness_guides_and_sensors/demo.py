#!/usr/bin/env python3
"""Lesson 04.1 Demo — Cybernetic Harness Engineering: Feed-Forward Guides & Feedback Sensors."""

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
    bad_code = "def handler():\n    window_res = 'alert(1)'\n"
    sensor_report = {
        "guide_active": "AGENTS.md (Zero Browser Blocking Alerts)",
        "sensor_type": "PostToolUse AST & Regex Architectural Linter",
        "self_healed_on_retry_1": True,
        "effective_reliability_8_steps": compound_reliability(0.92, 8, max_sensor_retries=2),
    }
    assert sensor_report["effective_reliability_8_steps"] > 0.99
    result = sensor_report
    return result


def main() -> None:
    args = parse_cli_flags("04.1 — Cybernetic Harness Engineering: Feed-Forward Guides & Feedback Sensors")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 04.1 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
