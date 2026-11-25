# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson l02_2 Reference Solution: Eval regression deltas, N+1 case synthesis & eval submit."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.offline import is_offline_mode, offline_mode_context
from google.agents.cli._agent_platform_types import types as ap_types


def compute_eval_delta(
    baseline: dict[str, float],
    candidate: dict[str, float],
    max_regression: float = 0.0,
) -> dict[str, Any]:
    """Compute metric deltas and flag regressions exceeding `max_regression`."""
    deltas: dict[str, float] = {}
    regressions: list[str] = []
    for metric in sorted(set(baseline) | set(candidate)):
        delta = round(float(candidate.get(metric, 0.0)) - float(baseline.get(metric, 0.0)), 4)
        deltas[metric] = delta
        if delta < -abs(max_regression):
            regressions.append(f"{metric} ({delta:+.4f})")
    return {
        "deltas": deltas,
        "regressions": regressions,
        "status": "REGRESSION_DETECTED" if regressions else "PROMOTE_ELIGIBLE",
    }


def build_n_plus_1_case(
    case_id: str,
    user_turn_1: str,
    agent_turn_1: str,
    user_followup: str,
) -> dict[str, Any]:
    """Construct a valid Shape B N+1 multi-turn EvalCase ending in a user event."""
    if not case_id.strip() or not user_followup.strip():
        raise ValueError("case_id and user_followup must be non-empty.")
    case = {
        "eval_case_id": case_id.strip(),
        "agent_data": {
            "turns": [
                {
                    "turn_index": 0,
                    "events": [
                        {
                            "author": "user",
                            "content": {"role": "user", "parts": [{"text": user_turn_1}]},
                        },
                        {
                            "author": "thelook_analyst",
                            "content": {"role": "model", "parts": [{"text": agent_turn_1}]},
                        },
                    ],
                },
                {
                    "turn_index": 1,
                    "events": [
                        {
                            "author": "user",
                            "content": {"role": "user", "parts": [{"text": user_followup}]},
                        }
                    ],
                },
            ]
        },
    }
    ap_types.EvalCase.model_validate(case)
    return case


def build_eval_submit_command(
    resource_name: str,
    dataset_path: str,
    dest_gcs_uri: str,
    metrics: list[str],
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `eval submit` argv list."""
    if not resource_name.strip():
        raise ValueError("resource_name must be non-empty.")
    if not dest_gcs_uri.startswith("gs://"):
        raise ValueError(f"dest_gcs_uri must start with 'gs://', got {dest_gcs_uri!r}.")
    if not metrics:
        raise ValueError("metrics must contain at least one metric name.")
    return [
        "agents-cli",
        "eval",
        "submit",
        "--resource-name",
        resource_name,
        "--dataset",
        dataset_path,
        "--dest",
        dest_gcs_uri,
        "--metrics",
        ",".join(metrics),
    ]


def run_checks(*, offline: bool = False) -> None:
    """Verify promotion delta, regression detection, N+1 case structure, and submit CLI flags."""
    prefix = "[offline] " if offline else ""
    improved = compute_eval_delta({"thelook_kpi_accuracy": 0.75}, {"thelook_kpi_accuracy": 1.0})
    assert improved["status"] == "PROMOTE_ELIGIBLE"
    assert improved["deltas"]["thelook_kpi_accuracy"] == 0.25

    regressed = compute_eval_delta({"thelook_kpi_accuracy": 1.0}, {"thelook_kpi_accuracy": 0.75})
    assert regressed["status"] == "REGRESSION_DETECTED"

    case = build_n_plus_1_case(
        "thelook_followup_1",
        "Top 3 categories?",
        "Outerwear & Coats, Jeans, Sweaters.",
        "Is a 620 USD coat return after 10 days eligible?",
    )
    ap_types.EvalCase.model_validate(case)
    assert len(case["agent_data"]["turns"]) == 2
    assert case["agent_data"]["turns"][-1]["events"][-1]["author"] == "user"

    cmd = build_eval_submit_command(
        "projects/your-gcp-project-id/locations/us-central1/reasoningEngines/thelook-analyst",
        "tests/eval/datasets/thelook_eval_dataset.json",
        "gs://your-gcp-project-id-adk-artifacts/evals/",
        ["FINAL_RESPONSE_QUALITY", "TOOL_USE_QUALITY"],
    )
    assert cmd[:3] == ["agents-cli", "eval", "submit"]
    assert "--dest" in cmd and "--resource-name" in cmd
    print(f"{prefix}All l02_2 solution checks passed (delta=+0.25 promoted, -0.25 blocked).")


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
    with offline_mode_context(True):
        run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
