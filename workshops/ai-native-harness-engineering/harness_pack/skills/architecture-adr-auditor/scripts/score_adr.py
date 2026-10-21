#!/usr/bin/env python3
"""Deterministic ADR scorer script for `architecture-adr-auditor` skill."""

from __future__ import annotations

import argparse
import json


def score_adr_spec(spec: dict) -> dict:
    pillars = {
        "determinism_boundary": 20 if spec.get("has_hooks", True) else 5,
        "kv_prefix_alignment": 20 if spec.get("kv_prefix_aligned", True) else 0,
        "orchestration_fit": 20 if spec.get("orchestration", "workflow_dag") in {"workflow_dag", "run_workflow"} else 10,
        "progressive_tooling": 20 if spec.get("tool_strategy", "progressive_skills") != "eager_mcp" else 4,
        "enterprise_governance": 20 if spec.get("has_governance", True) else 6,
    }
    total = sum(pillars.values())
    return {
        "skill": "architecture-adr-auditor",
        "total_score": total,
        "passed": total >= 80,
        "pillars": pillars,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score an AI-Native ADR JSON payload.")
    parser.add_argument(
        "--spec-json",
        type=str,
        default='{"model_tier":"gemini-3.8-flash","orchestration":"workflow_dag","tool_strategy":"progressive_skills","kv_prefix_aligned":true,"has_hooks":true,"has_governance":true}',
    )
    args = parser.parse_args()
    result = score_adr_spec(json.loads(args.spec_json))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
