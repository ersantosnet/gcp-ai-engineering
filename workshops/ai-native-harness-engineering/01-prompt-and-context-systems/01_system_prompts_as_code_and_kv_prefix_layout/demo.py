#!/usr/bin/env python3
"""Lesson 01.1 Demo — System Prompts as Code & 64-Token KV Prefix Cache Layout."""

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
    static_prefix = " ".join(f"invariant_rule_{i}" for i in range(640))
    turns = [f"Turn {i}: Audit module architecture" for i in range(1, 7)]
    broken = simulate_prefix_cache_turns(static_prefix, turns, inject_timestamp_at_top=True)
    aligned = simulate_prefix_cache_turns(static_prefix, turns, inject_timestamp_at_top=False)
    assert broken.cache_hit_rate == 0.0
    assert aligned.cache_hit_rate > 0.70
    result = {"broken_layout": broken.__dict__, "aligned_layout": aligned.__dict__}
    return result


def main() -> None:
    args = parse_cli_flags("01.1 — System Prompts as Code & 64-Token KV Prefix Cache Layout")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 01.1 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
