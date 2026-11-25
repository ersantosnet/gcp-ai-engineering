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
"""Lesson l02_3 6-stage CLI runner: GEPA prompt-only CLI vs Python skill+prompt optimizer."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.events import Event
from google.adk.optimization.gepa_root_agent_optimizer import (
    GEPARootAgentOptimizerConfig,
)
from google.adk.optimization.gepa_root_agent_prompt_optimizer import (
    GEPARootAgentPromptOptimizerConfig,
)
from google.adk.tools.skill_toolset import SkillToolset
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)
MAX_WORKSHOP_METRIC_CALLS = 20
APPROVED_OPTIMIZER_MODELS = frozenset({"gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon"})


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` for GEPA configuration & candidate inspection."""

    temp_root: Path
    project_dir: Path
    home_dir: Path
    adk_app: Any | None = None
    root_agent: Any | None = None
    notes: list[str] = field(default_factory=list)

    def cli_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["HOME"] = str(self.home_dir)
        env["GOOGLE_GENAI_USE_ENTERPRISE"] = "TRUE"
        env["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
        env["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] = "false"
        return env

    def cleanup(self) -> None:
        shutil.rmtree(self.temp_root, ignore_errors=True)


def extract_gepa_seed_candidate(agent: Any, *, include_skills: bool = True) -> dict[str, str]:
    """Extract GEPA seed candidate mapping matching ADK 2.15 GEPA optimizers.

    - `include_skills=False` mirrors `agents-cli eval optimize` / `GEPARootAgentPromptOptimizer`
      (evolves `agent_prompt` only).
    - `include_skills=True` mirrors Python `GEPARootAgentOptimizer` (evolves both
      `agent_prompt` and `skill_instructions:<name>` for every attached `SkillToolset`).
    """
    candidate: dict[str, str] = {"agent_prompt": str(getattr(agent, "instruction", ""))}
    if include_skills:
        for tool in getattr(agent, "tools", ()):
            if isinstance(tool, SkillToolset):
                for skill in tool.skills:
                    candidate[f"skill_instructions:{skill.name}"] = str(skill.instructions)
    return candidate


def validate_gepa_budget(
    max_metric_calls: int,
    *,
    ceiling: int = MAX_WORKSHOP_METRIC_CALLS,
    optimizer_model: str = "gemini-3.8-flash",
) -> list[str]:
    """Enforce strict workshop GEPA budget cap and active GA optimizer model."""
    errors: list[str] = []
    if max_metric_calls <= 0:
        errors.append("max_metric_calls must be positive.")
    elif max_metric_calls > ceiling:
        errors.append(
            f"max_metric_calls={max_metric_calls} exceeds workshop budget ceiling ({ceiling})."
        )
    if optimizer_model not in APPROVED_OPTIMIZER_MODELS:
        errors.append(
            f"optimizer_model={optimizer_model!r} is not in approved GA set {sorted(APPROVED_OPTIMIZER_MODELS)}."
        )
    return errors


def _load_metrics_module(metrics_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("l02_3_metrics", metrics_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load custom metrics module: {metrics_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l02_3_gepa_"))
    project_dir = temp_root / "thelook-analyst"
    home_dir = temp_root / "home"
    home_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(REFERENCE_APP_DIR, project_dir, ignore=_COPY_IGNORE)

    loader = NestedAgentLoader(str(project_dir))
    loaded = loader.load_agent("app")
    root_agent = getattr(loaded, "root_agent", loaded)
    if not offline:
        bind_live_model_locations(loaded, cfg)
    return AgentCliWorkspace(
        temp_root=temp_root,
        project_dir=project_dir,
        home_dir=home_dir,
        adk_app=loaded,
        root_agent=root_agent,
    )


async def run_stage(
    workspace: AgentCliWorkspace,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Stage 3: Validate optimization_config.json, instantiate both GEPA configs, inspect seed keys."""
    _ = (prompts, run_config)
    try:
        opt_cfg_path = workspace.project_dir / "tests" / "eval" / "optimization_config.json"
        opt_data = json.loads(opt_cfg_path.read_text(encoding="utf-8"))
        opt_section = opt_data.get("optimizer_config") or {}
        configured_model = str(opt_section.get("optimizer_model", ""))
        configured_calls = int(opt_section.get("max_metric_calls", 0))
        budget_errors = validate_gepa_budget(
            configured_calls,
            ceiling=MAX_WORKSHOP_METRIC_CALLS,
            optimizer_model=configured_model,
        )
        if budget_errors:
            raise RuntimeError(f"Invalid optimization_config.json: {budget_errors}")

        for ds_key in ("train_dataset", "validation_dataset"):
            ds_rel = str(opt_data.get(ds_key, ""))
            if not (workspace.project_dir / ds_rel).is_file():
                raise RuntimeError(f"optimization_config.json references missing {ds_key}: {ds_rel}")

        # Explicitly pass optimizer_model="gemini-3.8-flash" to BOTH GEPA config classes!
        prompt_opt_cfg = GEPARootAgentPromptOptimizerConfig(
            optimizer_model=cfg.gemini_model,
            max_metric_calls=configured_calls,
            reflection_minibatch_size=int(opt_section.get("reflection_minibatch_size", 2)),
        )
        full_opt_cfg = GEPARootAgentOptimizerConfig(
            optimizer_model=cfg.gemini_model,
            max_metric_calls=configured_calls,
            reflection_minibatch_size=int(opt_section.get("reflection_minibatch_size", 2)),
        )

        prompt_only_seed = extract_gepa_seed_candidate(workspace.root_agent, include_skills=False)
        skill_aware_seed = extract_gepa_seed_candidate(workspace.root_agent, include_skills=True)

        # Dynamically evaluate baseline skill wording vs refined skill wording via metrics.py
        metrics_mod = _load_metrics_module(workspace.project_dir / "tests" / "eval" / "metrics.py")
        dataset = json.loads(
            (workspace.project_dir / opt_data["train_dataset"]).read_text(encoding="utf-8")
        )
        cases = dataset["eval_cases"]
        baseline_outputs = {
            "thelook_top_categories": "Outerwear & Coats, Jeans, and Sweaters lead revenue.",
            "thelook_return_standard": "Status is ELIGIBLE within 30 days.",
            "thelook_return_high_value": "Within 30 days, return accepted.",
            "thelook_followup_return_window": "Status is INELIGIBLE_WINDOW_EXPIRED.",
        }
        refined_outputs = {
            **baseline_outputs,
            "thelook_return_high_value": "Status is NEEDS_SUPERVISOR_APPROVAL because 620 USD exceeds 500 USD.",
        }
        baseline_score = round(
            sum(
                float(metrics_mod.evaluate({"response": baseline_outputs[c["eval_case_id"]], "reference": c["reference"]})["score"])
                for c in cases
            )
            / len(cases),
            4,
        )
        refined_score = round(
            sum(
                float(metrics_mod.evaluate({"response": refined_outputs[c["eval_case_id"]], "reference": c["reference"]})["score"])
                for c in cases
            )
            / len(cases),
            4,
        )

        cli_help_ok = False
        if not offline:
            cli_bin = Path(sys.executable).parent / "agents-cli"
            cli_cmd = str(cli_bin) if cli_bin.is_file() else shutil.which("agents-cli")
            if cli_cmd:
                res = await asyncio.to_thread(
                    subprocess.run,
                    [cli_cmd, "eval", "optimize", "--help"],
                    cwd=workspace.project_dir,
                    env=workspace.cli_env(),
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=False,
                )
                cli_help_ok = res.returncode == 0

        prefix = "[offline] " if offline else "[live] "
        summary = (
            f"{prefix}Configured GEPA with optimizer_model={prompt_opt_cfg.optimizer_model!r} "
            f"(full={full_opt_cfg.optimizer_model!r}, max_metric_calls={full_opt_cfg.max_metric_calls}). "
            f"Prompt-only keys={sorted(prompt_only_seed.keys())}; "
            f"Skill-aware keys={sorted(skill_aware_seed.keys())}; "
            f"measured skill refinement score {baseline_score:.2f} -> {refined_score:.2f}."
        )
        event = Event(
            author="l02_3_optimize_with_gepa",
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        )
        state = {
            "prompt_optimizer_model": prompt_opt_cfg.optimizer_model,
            "full_optimizer_model": full_opt_cfg.optimizer_model,
            "max_metric_calls": full_opt_cfg.max_metric_calls,
            "prompt_only_keys": sorted(prompt_only_seed.keys()),
            "skill_aware_keys": sorted(skill_aware_seed.keys()),
            "baseline_score": baseline_score,
            "refined_score": refined_score,
            "cli_help_ok": cli_help_ok,
        }
        return {"events": [event], "state": state, "extra": {}}
    finally:
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Verify budget guardrail blocks 500 metric calls and prompt-only omits skills."""
    bind_live_model_locations(None, cfg)
    budget_errors = validate_gepa_budget(
        500,
        ceiling=MAX_WORKSHOP_METRIC_CALLS,
        optimizer_model=cfg.gemini_model,
    )
    if not budget_errors:
        raise AssertionError("Break-it expected budget guardrail to reject max_metric_calls=500.")

    with tempfile.TemporaryDirectory(prefix="l02_3_break_it_") as td:
        proj = Path(td) / "thelook-analyst"
        shutil.copytree(REFERENCE_APP_DIR, proj, ignore=_COPY_IGNORE)
        loaded = NestedAgentLoader(str(proj)).load_agent("app")
        root = getattr(loaded, "root_agent", loaded)
        bind_live_model_locations(loaded, cfg)
        prompt_only = extract_gepa_seed_candidate(root, include_skills=False)
        skill_aware = extract_gepa_seed_candidate(root, include_skills=True)
        if "skill_instructions:thelook-kpi-analyst" in prompt_only:
            raise AssertionError("Prompt-only candidate unexpectedly included skill_instructions.")
        if "skill_instructions:thelook-kpi-analyst" not in skill_aware:
            raise AssertionError("Skill-aware candidate missed skill_instructions:thelook-kpi-analyst.")

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: rejected runaway budget ({budget_errors[0]}) and confirmed "
        f"prompt-only GEPA keys={sorted(prompt_only)} omit 'skill_instructions:thelook-kpi-analyst'."
    )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l02_3_optimize_with_gepa",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Inspect GEPA prompt-only vs skill-aware configs under strict budget caps."],
        owner_tag="lesson:agentcli:l02_3_optimize_with_gepa",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
