# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l07_1: Building a validated ADK 2.15 rubric EvalConfig."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_metrics import (
    JudgeModelOptions,
    PrebuiltMetrics,
    RubricsBasedCriterion,
)
from google.adk.evaluation.eval_rubrics import Rubric, RubricContent


def build_rubric_eval_config(
    *,
    trajectory_threshold: float = 1.0,
    rubric_threshold: float = 0.8,
) -> EvalConfig:
    """Return a validated ADK 2.15 EvalConfig using GA `gemini-3.8-flash` rubric judge."""
    if not (0.0 <= trajectory_threshold <= 1.0) or not (0.0 <= rubric_threshold <= 1.0):
        raise ValueError("Thresholds must lie within [0.0, 1.0].")
    rubric_criterion = RubricsBasedCriterion(
        threshold=rubric_threshold,
        judge_model_options=JudgeModelOptions(judge_model="gemini-3.8-flash"),
        rubrics=[
            Rubric(
                rubric_id="thelook_grounded_accuracy",
                rubric_content=RubricContent(
                    text_property="Response accurately reflects tool outputs and cites policy IDs when applicable."
                ),
            )
        ],
    )
    return EvalConfig(
        criteria={
            PrebuiltMetrics.TOOL_TRAJECTORY_AVG_SCORE.value: trajectory_threshold,
            PrebuiltMetrics.RUBRIC_BASED_FINAL_RESPONSE_QUALITY_V1.value: rubric_criterion,
        }
    )


def run_checks(offline: bool = True) -> None:
    cfg = build_rubric_eval_config(trajectory_threshold=1.0, rubric_threshold=0.8)
    assert cfg.criteria["tool_trajectory_avg_score"] == 1.0
    crit = cfg.criteria["rubric_based_final_response_quality_v1"]
    assert isinstance(crit, RubricsBasedCriterion)
    assert crit.judge_model_options.judge_model == "gemini-3.8-flash"
    serialized = cfg.model_dump_json()
    assert "trajectory_match" not in serialized and "semantic_similarity" not in serialized
    assert '"gemini-3.8-flash"' in serialized
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l07_1 solution checks passed: criteria={sorted(cfg.criteria.keys())}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l07_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
