# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 5.3: Online Evaluation, Cloud Monitoring Quality Alerts & Loss Clusters."""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from adk_lab.config import is_placeholder_project
from adk_lab.offline import activate_offline_mode, is_offline_mode

OOTB_METRICS: frozenset[str] = frozenset(
    {
        "FINAL_RESPONSE_MATCH",
        "FINAL_RESPONSE_QUALITY",
        "FINAL_RESPONSE_REFERENCE_FREE",
        "GECKO_TEXT2IMAGE",
        "GECKO_TEXT2VIDEO",
        "GENERAL_QUALITY",
        "GROUNDING",
        "HALLUCINATION",
        "INSTRUCTION_FOLLOWING",
        "MULTI_TURN_GENERAL_QUALITY",
        "MULTI_TURN_TASK_SUCCESS",
        "MULTI_TURN_TEXT_QUALITY",
        "MULTI_TURN_TOOL_USE_QUALITY",
        "MULTI_TURN_TRAJECTORY_QUALITY",
        "SAFETY",
        "TEXT_QUALITY",
        "TOOL_USE_QUALITY",
    }
)


def build_quality_alert_policy(
    project_id: str,
    metric_name: str,
    threshold: float,
    *,
    alignment_seconds: int = 600,
    min_sample_rate: float = 0.05,
) -> dict[str, Any]:
    """Construct a Cloud Monitoring quality alert policy over `online_evaluator/scores`."""
    clean_project = project_id.strip()
    clean_metric = metric_name.strip().upper()

    if not clean_project or is_placeholder_project(clean_project):
        raise ValueError(f"Invalid or placeholder project_id: {project_id!r}")
    if clean_metric not in OOTB_METRICS:
        raise ValueError(f"Unknown metric {metric_name!r}; must be one of the 17 official OOTB metrics.")
    if not (0.0 < float(threshold) <= 1.0):
        raise ValueError(f"threshold must satisfy 0.0 < threshold <= 1.0 (got {threshold!r}).")
    if int(alignment_seconds) < 600:
        raise ValueError(
            f"alignment_seconds must be >= 600 (10-minute OnlineEvaluatorService loop) to avoid alert fatigue (got {alignment_seconds})."
        )
    if not (0.0 < float(min_sample_rate) <= 0.5):
        raise ValueError(
            f"min_sample_rate must satisfy 0.0 < rate <= 0.5 to bound AutoRater grading spend (got {min_sample_rate})."
        )

    filter_expr = (
        'metric.type = "aiplatform.googleapis.com/online_evaluator/scores" '
        f'AND metric.labels.metric_name = "{clean_metric}"'
    )
    return {
        "displayName": f"TheLook Analyst Quality Alert ({clean_metric} < {threshold:.2f})",
        "project": clean_project,
        "combiner": "OR",
        "online_evaluator_sampling_rate": round(float(min_sample_rate), 4),
        "conditions": [
            {
                "displayName": f"{clean_metric} rolling mean below {threshold:.2f}",
                "conditionThreshold": {
                    "filter": filter_expr,
                    "comparison": "COMPARISON_LT",
                    "thresholdValue": round(float(threshold), 4),
                    "duration": f"{int(alignment_seconds)}s",
                    "aggregations": [
                        {
                            "alignmentPeriod": f"{int(alignment_seconds)}s",
                            "perSeriesAligner": "ALIGN_MEAN",
                        }
                    ],
                },
            }
        ],
        "enabled": True,
    }


def cluster_eval_failures(
    records: list[dict[str, Any]],
    *,
    threshold: float = 0.85,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    """Aggregate failing evaluation records (`score < threshold`) into ranked root-cause loss clusters."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in records:
        score = float(row.get("score", 1.0))
        if score < float(threshold):
            category = str(row.get("failure_category") or "uncategorized_failure").strip()
            grouped[category].append(row)

    clusters: list[dict[str, Any]] = []
    for category, items in grouped.items():
        avg_score = sum(float(i.get("score", 0.0)) for i in items) / len(items)
        clusters.append(
            {
                "failure_category": category,
                "count": len(items),
                "mean_score": round(avg_score, 4),
                "sample_case_ids": [str(i.get("case_id", "")) for i in items[:3]],
            }
        )
    clusters.sort(key=lambda item: (-item["count"], item["mean_score"], item["failure_category"]))
    return clusters[: max(1, int(top_k))]


def run_checks(*, offline: bool = True) -> None:
    """Validate Cloud Monitoring alert policy guards and failure clustering."""
    if offline:
        activate_offline_mode(True)

    policy = build_quality_alert_policy(
        project_id="thelook-prod-demo",
        metric_name="MULTI_TURN_TASK_SUCCESS",
        threshold=0.85,
        alignment_seconds=600,
        min_sample_rate=0.05,
    )
    cond = policy["conditions"][0]["conditionThreshold"]
    assert 'metric.type = "aiplatform.googleapis.com/online_evaluator/scores"' in cond["filter"]
    assert cond["duration"] == "600s"
    assert policy["online_evaluator_sampling_rate"] == 0.05

    # Negative guards: 100% sample rate and 0s alert window must raise ValueError
    for bad_kwargs in (
        {"alignment_seconds": 0, "min_sample_rate": 0.05},
        {"alignment_seconds": 600, "min_sample_rate": 1.0},
    ):
        try:
            build_quality_alert_policy(
                "thelook-prod-demo",
                "MULTI_TURN_TASK_SUCCESS",
                0.85,
                **bad_kwargs,
            )
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for {bad_kwargs}")

    clusters = cluster_eval_failures(
        [
            {"case_id": "c1", "score": 0.40, "failure_category": "missing_partition_filter"},
            {"case_id": "c2", "score": 0.50, "failure_category": "missing_partition_filter"},
            {"case_id": "c3", "score": 0.60, "failure_category": "invalid_product_category"},
            {"case_id": "c4", "score": 0.96, "failure_category": "none"},
        ],
        threshold=0.85,
        top_k=3,
    )
    assert len(clusters) == 2
    assert clusters[0]["failure_category"] == "missing_partition_filter"
    assert clusters[0]["count"] == 2

    print("[PASS] l05_3_online_evaluation_and_quality_alerts solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
