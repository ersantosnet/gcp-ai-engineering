# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 5.3 Demo: Online Evaluation (`OnlineEvaluatorService`), Quality Alerts & Failure Clusters."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
OWNER_TAG = "l05_3_online_eval"

_EVAL_STREAM_RECORDS: list[dict[str, Any]] = [
    {"case_id": "turn-101", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.94, "failure_category": "none"},
    {"case_id": "turn-102", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.42, "failure_category": "missing_partition_filter"},
    {"case_id": "turn-103", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.55, "failure_category": "missing_partition_filter"},
    {"case_id": "turn-104", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.48, "failure_category": "missing_partition_filter"},
    {"case_id": "turn-105", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.65, "failure_category": "invalid_product_category"},
    {"case_id": "turn-106", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.72, "failure_category": "tool_timeout"},
    {"case_id": "turn-107", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.96, "failure_category": "none"},
    {"case_id": "turn-108", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.95, "failure_category": "none"},
    {"case_id": "turn-109", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.93, "failure_category": "none"},
    {"case_id": "turn-110", "metric": "MULTI_TURN_TASK_SUCCESS", "score": 0.80, "failure_category": "invalid_product_category"},
]


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l05_3_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 5.3 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Build lightweight online-evaluation triage narrator agent."""
    return LlmAgent(
        name="thelook_quality_monitor",
        model=cfg.gemini_model,
        description="Summarizes online evaluation drift alerts and loss clusters for TheLook Analyst.",
        instruction=(
            "Summarize rolling online evaluation scores, Cloud Monitoring quality alert status on "
            "`aiplatform.googleapis.com/online_evaluator/scores`, and top failure clusters."
        ),
    )


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Evaluate sampled stream, build Cloud Monitoring alert policy, and cluster failures."""
    sol = _load_solution_module()
    safe_proj = "thelook-prod-demo" if offline else cfg.project_id
    threshold = 0.85

    rolling_mean = round(sum(r["score"] for r in _EVAL_STREAM_RECORDS) / len(_EVAL_STREAM_RECORDS), 4)
    drift_triggered = rolling_mean < threshold
    clusters = sol.cluster_eval_failures(_EVAL_STREAM_RECORDS, threshold=threshold, top_k=3)
    policy = sol.build_quality_alert_policy(
        project_id=safe_proj,
        metric_name="MULTI_TURN_TASK_SUCCESS",
        threshold=threshold,
        alignment_seconds=600,
        min_sample_rate=0.05,
    )

    with tempfile.TemporaryDirectory(prefix="adk_l05_3_eval_") as tmp_dir:
        result_file = Path(tmp_dir) / "eval_snapshot.json"
        result_file.write_text(
            json.dumps({"rolling_mean": rolling_mean, "records": _EVAL_STREAM_RECORDS}, indent=2),
            encoding="utf-8",
        )
        analyze_cmd = (
            f"agents-cli eval analyze --eval-result {result_file.name} "
            "--metric multi_turn_task_success --top-k 5 --output-format json"
        )
        ci_gate_cmd = (
            "agents-cli eval run --dataset tests/eval/datasets/thelook_eval_dataset.json "
            "--qps 10.0 --fail-under MULTI_TURN_TASK_SUCCESS=0.85"
        )

    prefix = "[offline] " if offline else "[live] "
    print(
        f"{prefix}Rolling MULTI_TURN_TASK_SUCCESS={rolling_mean:.4f} (threshold={threshold:.2f}, "
        f"alert_triggered={drift_triggered})."
    )
    print(f"{prefix}Top failure cluster: {clusters[0]}")
    print(f"{prefix}Loss-cluster CLI: {analyze_cmd}")
    print(f"{prefix}CI regression gate (agents-cli 1.15.0): {ci_gate_cmd}")

    runner = InMemoryRunner(agent=target, app_name="l05_3_online_evaluation_and_quality_alerts")
    await runner.session_service.create_session(
        app_name="l05_3_online_evaluation_and_quality_alerts",
        user_id="ops_learner",
        session_id="l05_3_session",
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l05_3_session",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    state = {
        "rolling_mean": rolling_mean,
        "drift_alert_triggered": drift_triggered,
        "top_cluster": clusters[0]["failure_category"],
        "alert_policy_metric": "aiplatform.googleapis.com/online_evaluator/scores",
        "sample_rate": policy["online_evaluator_sampling_rate"],
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Reject 100% online sampling (cost explosion) and 0s alert windows (paging fatigue)."""
    sol = _load_solution_module()
    caught: list[str] = []
    for desc, kwargs in (
        ("100% sample rate", {"alignment_seconds": 600, "min_sample_rate": 1.0}),
        ("0s alert duration", {"alignment_seconds": 0, "min_sample_rate": 0.05}),
    ):
        try:
            sol.build_quality_alert_policy("thelook-prod-demo", "MULTI_TURN_TASK_SUCCESS", 0.85, **kwargs)
        except ValueError as exc:
            caught.append(f"Blocked {desc}: {exc}")

    prefix = "[offline] " if offline else "[live] "
    return prefix + "Break-It prevented alert fatigue & AutoRater cost spikes: " + "; ".join(caught)


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l05_3_online_evaluation_and_quality_alerts",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        runner_fn=run_stage3,
        break_it_fn=run_break_it,
        prompts=[
            "Summarize the online evaluation drift alert on aiplatform.googleapis.com/online_evaluator/scores and top failure clusters."
        ],
        owner_tag=OWNER_TAG,
        required_apis=(),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
