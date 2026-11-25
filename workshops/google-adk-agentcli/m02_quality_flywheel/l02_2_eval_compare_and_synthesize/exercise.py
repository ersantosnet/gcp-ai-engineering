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
"""Lesson l02_2 Exercise: Eval regression deltas, N+1 case synthesis & eval submit CLI builder."""

from __future__ import annotations

from typing import Any

from google.agents.cli._agent_platform_types import types as ap_types


def compute_eval_delta(
    baseline: dict[str, float],
    candidate: dict[str, float],
    max_regression: float = 0.0,
) -> dict[str, Any]:
    """TODO: Compute per-metric deltas and return `REGRESSION_DETECTED` or `PROMOTE_ELIGIBLE`."""
    raise NotImplementedError("Implement compute_eval_delta().")


def build_n_plus_1_case(
    case_id: str,
    user_turn_1: str,
    agent_turn_1: str,
    user_followup: str,
) -> dict[str, Any]:
    """TODO: Return a Shape B N+1 EvalCase (`eval_case_id` + ConversationTurn/AgentEvent ending on `author: 'user'`)."""
    raise NotImplementedError("Implement build_n_plus_1_case().")


def build_eval_submit_command(
    resource_name: str,
    dataset_path: str,
    dest_gcs_uri: str,
    metrics: list[str],
) -> list[str]:
    """TODO: Build canonical `agents-cli eval submit` argv list validating `gs://` destination."""
    raise NotImplementedError("Implement build_eval_submit_command().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    good = compute_eval_delta({"thelook_kpi_accuracy": 0.75}, {"thelook_kpi_accuracy": 1.0})
    assert good["status"] == "PROMOTE_ELIGIBLE"
    case = build_n_plus_1_case("c1", "Hi", "Hello", "Check 620 USD return?")
    ap_types.EvalCase.model_validate(case)
    assert len(case["agent_data"]["turns"]) == 2
    assert case["agent_data"]["turns"][-1]["events"][-1]["author"] == "user"
    cmd = build_eval_submit_command("projects/p/locations/us-central1/reasoningEngines/r", "ds.json", "gs://b/e/", ["GROUNDING"])
    assert cmd[:3] == ["agents-cli", "eval", "submit"]
    print("All l02_2 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
