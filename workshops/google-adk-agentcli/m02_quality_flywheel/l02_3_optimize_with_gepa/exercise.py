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
"""Lesson l02_3 Exercise: GEPA seed extraction, budget guardrails & eval optimize CLI builder."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2] / "reference_app"


def extract_gepa_seed_candidate(agent: Any, *, include_skills: bool = True) -> dict[str, str]:
    """TODO: Extract `agent_prompt` and (when `include_skills=True`) `skill_instructions:<name>` keys."""
    raise NotImplementedError("Implement extract_gepa_seed_candidate().")


def validate_gepa_budget(
    max_metric_calls: int,
    *,
    ceiling: int = 20,
    optimizer_model: str = "gemini-3.8-flash",
) -> list[str]:
    """TODO: Reject non-positive/over-ceiling `max_metric_calls` and non-approved optimizer models."""
    raise NotImplementedError("Implement validate_gepa_budget().")


def build_eval_optimize_command(
    dataset: str,
    target_metric: str,
    config: str = "tests/eval/optimization_config.json",
) -> list[str]:
    """TODO: Build canonical `agents-cli eval optimize` argv list."""
    raise NotImplementedError("Implement build_eval_optimize_command().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    loaded = NestedAgentLoader(str(REFERENCE_APP_DIR)).load_agent("app")
    root = getattr(loaded, "root_agent", loaded)
    keys = sorted(extract_gepa_seed_candidate(root, include_skills=True).keys())
    assert keys == ["agent_prompt", "skill_instructions:thelook-kpi-analyst"]
    assert validate_gepa_budget(12, ceiling=20, optimizer_model="gemini-3.8-flash") == []
    cmd = build_eval_optimize_command("tests/eval/datasets/thelook_eval_dataset.json", "final_response_match_v2")
    assert cmd[:3] == ["agents-cli", "eval", "optimize"]
    print("All l02_3 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
