#!/usr/bin/env python3
"""Lesson 01.2 Demo — Grammar-Constrained Outputs, Tool Schemas & Debiased Rubrics."""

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
    from pydantic import BaseModel, Field

    class ToolCallAudit(BaseModel):
        tool_name: str = Field(description="Selected tool identifier")
        mode: str = Field(pattern="^(AUTO|ANY|NONE|VALIDATED)$")
        debiased_score: float = Field(ge=0.0, le=1.0)

    sample = ToolCallAudit(tool_name="score_adr", mode="VALIDATED", debiased_score=0.94)
    # Position-debiased judge averages score(A, B) and score(B, A)
    forward_score, reverse_score = 0.92, 0.96
    consensus = round((forward_score + reverse_score) / 2.0, 4)
    assert consensus == 0.94
    result = {"validated_schema": sample.model_dump(), "debiased_consensus": consensus}
    return result


def main() -> None:
    args = parse_cli_flags("01.2 — Grammar-Constrained Outputs, Tool Schemas & Debiased Rubrics")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 01.2 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
