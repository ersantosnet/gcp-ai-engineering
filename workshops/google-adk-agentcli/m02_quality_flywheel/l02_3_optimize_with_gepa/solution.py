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
"""Lesson l02_3 Reference Solution: GEPA seed extraction, budget guardrails & eval optimize."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.offline import is_offline_mode, offline_mode_context
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.optimization.gepa_root_agent_optimizer import (
    GEPARootAgentOptimizerConfig,
)
from google.adk.optimization.gepa_root_agent_prompt_optimizer import (
    GEPARootAgentPromptOptimizerConfig,
)
from google.adk.tools.skill_toolset import SkillToolset

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2] / "reference_app"
APPROVED_MODELS = frozenset({"gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon"})


def extract_gepa_seed_candidate(agent: Any, *, include_skills: bool = True) -> dict[str, str]:
    """Extract `agent_prompt` plus optional `skill_instructions:<name>` entries for GEPA."""
    seed: dict[str, str] = {"agent_prompt": str(getattr(agent, "instruction", ""))}
    if include_skills:
        for tool in getattr(agent, "tools", ()):
            if isinstance(tool, SkillToolset):
                for skill in tool.skills:
                    seed[f"skill_instructions:{skill.name}"] = str(skill.instructions)
    return seed


def validate_gepa_budget(
    max_metric_calls: int,
    *,
    ceiling: int = 20,
    optimizer_model: str = "gemini-3.8-flash",
) -> list[str]:
    """Validate GEPA `max_metric_calls` cap and active GA optimizer model ID."""
    errors: list[str] = []
    if max_metric_calls <= 0:
        errors.append("max_metric_calls must be greater than 0.")
    elif max_metric_calls > ceiling:
        errors.append(f"max_metric_calls={max_metric_calls} exceeds budget ceiling {ceiling}.")
    if optimizer_model not in APPROVED_MODELS:
        errors.append(f"optimizer_model={optimizer_model!r} is not approved; use one of {sorted(APPROVED_MODELS)}.")
    return errors


def build_eval_optimize_command(
    dataset: str,
    target_metric: str,
    config: str = "tests/eval/optimization_config.json",
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `eval optimize` argv list."""
    if not dataset.strip() or not target_metric.strip():
        raise ValueError("dataset and target_metric must be non-empty.")
    return [
        "agents-cli",
        "eval",
        "optimize",
        "--dataset",
        dataset,
        "--target-metric",
        target_metric,
        "--config",
        config,
    ]


def run_checks(*, offline: bool = False) -> None:
    """Verify prompt-only vs skill-aware seed keys, explicit gemini-3.8-flash configs, and budgets."""
    prefix = "[offline] " if offline else ""
    if offline:
        os.environ["ADK_OFFLINE"] = "1"
    loaded = NestedAgentLoader(str(REFERENCE_APP_DIR)).load_agent("app")
    root = getattr(loaded, "root_agent", loaded)

    prompt_only = extract_gepa_seed_candidate(root, include_skills=False)
    skill_aware = extract_gepa_seed_candidate(root, include_skills=True)
    assert sorted(prompt_only.keys()) == ["agent_prompt"]
    assert sorted(skill_aware.keys()) == ["agent_prompt", "skill_instructions:thelook-kpi-analyst"]

    prompt_cfg = GEPARootAgentPromptOptimizerConfig(
        optimizer_model="gemini-3.8-flash",
        max_metric_calls=12,
        reflection_minibatch_size=2,
    )
    full_cfg = GEPARootAgentOptimizerConfig(
        optimizer_model="gemini-3.8-flash",
        max_metric_calls=12,
        reflection_minibatch_size=2,
    )
    assert prompt_cfg.optimizer_model == "gemini-3.8-flash"
    assert full_cfg.optimizer_model == "gemini-3.8-flash"
    assert validate_gepa_budget(12, ceiling=20, optimizer_model="gemini-3.8-flash") == []
    assert validate_gepa_budget(500, ceiling=20, optimizer_model="gemini-3.8-flash")

    cmd = build_eval_optimize_command(
        "tests/eval/datasets/thelook_eval_dataset.json",
        "final_response_match_v2",
    )
    assert cmd[:3] == ["agents-cli", "eval", "optimize"]
    print(f"{prefix}All l02_3 solution checks passed (prompt_keys=1, skill_aware_keys=2, model=gemini-3.8-flash).")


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
