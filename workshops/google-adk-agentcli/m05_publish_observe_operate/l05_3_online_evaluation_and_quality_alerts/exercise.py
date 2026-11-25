# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 5.3: Build Cloud Monitoring quality alert policies and cluster evaluation failures."""

from __future__ import annotations

from typing import Any


def build_quality_alert_policy(
    project_id: str,
    metric_name: str,
    threshold: float,
    *,
    alignment_seconds: int = 600,
    min_sample_rate: float = 0.05,
) -> dict[str, Any]:
    """Build a Cloud Monitoring alert policy targeting `aiplatform.googleapis.com/online_evaluator/scores`.

    Requirements:
      1. Validate `metric_name` is one of the 17 official `agents-cli 1.15.0` OOTB metrics.
      2. Validate `0.0 < threshold <= 1.0`, `alignment_seconds >= 600`, and `0.0 < min_sample_rate <= 0.5`.
      3. Emit a Cloud Monitoring policy dict with `combiner="OR"`, `online_evaluator_sampling_rate`,
         and a `conditionThreshold` targeting `metric.type="aiplatform.googleapis.com/online_evaluator/scores"`,
         `comparison="COMPARISON_LT"`, `thresholdValue=threshold`, and `duration=f"{alignment_seconds}s"`.
    """
    raise NotImplementedError(
        "Implement build_quality_alert_policy() in exercise.py (see solution.py for reference)."
    )


def cluster_eval_failures(
    records: list[dict[str, Any]],
    *,
    threshold: float = 0.85,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Group failed evaluation turns (`score < threshold`) by `failure_category` and return top-K clusters."""
    raise NotImplementedError(
        "Implement cluster_eval_failures() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify Cloud Monitoring quality alert policy and failure clustering contracts."""
    policy = build_quality_alert_policy(
        project_id="thelook-prod-demo",
        metric_name="MULTI_TURN_TASK_SUCCESS",
        threshold=0.85,
        alignment_seconds=600,
        min_sample_rate=0.05,
    )
    assert "aiplatform.googleapis.com/online_evaluator/scores" in str(policy)
    clusters = cluster_eval_failures(
        [
            {"case_id": "c1", "score": 0.4, "failure_category": "missing_partition_filter"},
            {"case_id": "c2", "score": 0.95, "failure_category": "none"},
        ]
    )
    assert len(clusters) == 1


if __name__ == "__main__":
    run_checks()
