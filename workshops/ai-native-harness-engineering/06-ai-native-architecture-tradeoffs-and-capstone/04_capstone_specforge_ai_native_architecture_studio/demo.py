#!/usr/bin/env python3
"""Lesson 06.4 Demo — Capstone: SpecForge AI-Native Architecture Studio (`127.0.0.1:8088`)."""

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
    server_py = Path(__file__).resolve().parent / "app" / "server.py"
    out = json.loads(subprocess.check_output([sys.executable, str(server_py), "--self-test"], text=True))
    assert out["status"] == "PASS"
    result = out
    return result


def main() -> None:
    args = parse_cli_flags("06.4 — Capstone: SpecForge AI-Native Architecture Studio (`127.0.0.1:8088`)")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 06.4 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
