#!/usr/bin/env python3
"""Lesson 06.3 Demo — Transcript Auditing (`transcript.jsonl`), OpenTelemetry Spans & OWASP Agentic Gates."""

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
    sample_transcript = [
        {"step_index": 0, "type": "USER_INPUT", "content": "Audit MCP config"},
        {"step_index": 1, "type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file"}], "truncated_fields": ["thinking"]},
        {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "Audit complete", "assistToken": "otel-span-9921"},
    ]
    needs_full_log_lines = [s["step_index"] for s in sample_transcript if "truncated_fields" in s]
    owasp_checks = {"ASI02_tool_misuse": "PASS", "ASI03_privilege_abuse": "PASS", "ASI08_cascading_failures": "PASS", "ASI10_rogue_agents": "PASS"}
    assert needs_full_log_lines == [1]
    result = {"steps_requiring_transcript_full": needs_full_log_lines, "owasp_agentic_gates": owasp_checks}
    return result


def main() -> None:
    args = parse_cli_flags("06.3 — Transcript Auditing (`transcript.jsonl`), OpenTelemetry Spans & OWASP Agentic Gates")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 06.3 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
