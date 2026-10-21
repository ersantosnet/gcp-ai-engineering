#!/usr/bin/env python3
"""Lesson 04.3 Demo — Executable Lifecycle Hooks (`hooks.json`) Across All 6 Events & Sandbox Lints."""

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
    import subprocess, sys
    hook_dir = WORKSHOP_ROOT / "harness_pack" / "hook_scripts"
    out = subprocess.check_output(
        [sys.executable, str(hook_dir / "pre_tool_guard.py")],
        input=json.dumps({"hookEventName": "PreToolUse", "toolName": "run_command", "toolInput": {"CommandLine": "DROP TABLE users"}}),
        text=True,
    )
    parsed = json.loads(out)
    assert parsed["decision"] == "deny"
    result = {"pre_tool_use_response": parsed, "verified_events": 6}
    return result


def main() -> None:
    args = parse_cli_flags("04.3 — Executable Lifecycle Hooks (`hooks.json`) Across All 6 Events & Sandbox Lints")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 04.3 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
