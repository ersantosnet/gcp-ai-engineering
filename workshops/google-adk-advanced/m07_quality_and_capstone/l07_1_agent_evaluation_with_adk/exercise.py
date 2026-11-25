# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l07_1: Building a validated ADK 2.15 rubric EvalConfig."""

from __future__ import annotations

from google.adk.evaluation.eval_config import EvalConfig


def build_rubric_eval_config(
    *,
    trajectory_threshold: float = 1.0,
    rubric_threshold: float = 0.8,
) -> EvalConfig:
    """Build an ADK 2.15 `EvalConfig` with trajectory + GA `gemini-3.8-flash` rubric criteria.

    TODO:
      1. Validate `0.0 <= trajectory_threshold <= 1.0` and `0.0 <= rubric_threshold <= 1.0`.
      2. Construct `EvalConfig` with:
         - `PrebuiltMetrics.TOOL_TRAJECTORY_AVG_SCORE.value`: `trajectory_threshold`
         - `PrebuiltMetrics.RUBRIC_BASED_FINAL_RESPONSE_QUALITY_V1.value`: `RubricsBasedCriterion`
           pinned to `JudgeModelOptions(judge_model="gemini-3.8-flash")` (GA Gemini 3.8 series)
           and at least 1 `Rubric`.
      3. Return the validated `EvalConfig`.
    """
    raise NotImplementedError("TODO: Implement build_rubric_eval_config in l07_1/exercise.py")


def run_checks() -> None:
    cfg = build_rubric_eval_config(trajectory_threshold=1.0, rubric_threshold=0.8)
    assert "tool_trajectory_avg_score" in cfg.criteria
    assert "rubric_based_final_response_quality_v1" in cfg.criteria


if __name__ == "__main__":
    run_checks()
