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
"""Lesson l02_1 6-stage CLI runner: Canonical eval datasets, 17 OOTB metrics & custom rubrics."""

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

import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.events import extract_final_text
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import RunConfig
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.runners import InMemoryRunner
from google.agents.cli._agent_platform_types import types as ap_types
from google.agents.cli.eval.cmd_generate import split_case_history
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)

OOTB_EVAL_METRICS: frozenset[str] = frozenset(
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


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` for evaluation verification."""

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


def _extract_prompt_text(prompt_val: Any) -> str:
    """Extract prompt text from a `genai.types.Content` dict or plain string."""
    if isinstance(prompt_val, str):
        return prompt_val
    if isinstance(prompt_val, dict):
        parts = prompt_val.get("parts") or []
        if isinstance(parts, list):
            return " ".join(
                str(p["text"]) for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)
            )
    return str(prompt_val or "")


def validate_eval_dataset(dataset: dict[str, Any]) -> list[str]:
    """Validate canonical `eval_cases` dataset covering Shape A and Shape B N+1 cases."""
    errors: list[str] = []
    cases = dataset.get("eval_cases")
    if not isinstance(cases, list) or not cases:
        return ["Dataset must define a non-empty 'eval_cases' list."]

    for idx, case in enumerate(cases):
        if not isinstance(case, dict):
            errors.append(f"Case {idx} must be a JSON object.")
            continue
        if "prompt" not in case and "agent_data" not in case:
            errors.append(f"Case {idx} must provide either 'prompt' (Shape A) or 'agent_data.turns' (Shape B).")
            continue
        try:
            typed_case = ap_types.EvalCase.model_validate(case)
            split_case_history(typed_case)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Case {idx} failed EvalCase / N+1 validation: {exc}")
    return errors


def validate_eval_config(config: dict[str, Any], ootb_metrics: set[str] | frozenset[str]) -> list[str]:
    """Validate `metrics_to_run` entries against the 17 OOTB metrics plus declared `custom_metrics`."""
    errors: list[str] = []
    metrics_to_run = config.get("metrics_to_run")
    if not isinstance(metrics_to_run, list) or not metrics_to_run:
        return ["Config must define a non-empty 'metrics_to_run' list."]

    custom_names: set[str] = set()
    for item in config.get("custom_metrics") or []:
        if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip():
            custom_names.add(item["name"].strip())

    allowed = set(ootb_metrics) | custom_names
    for metric in metrics_to_run:
        if not isinstance(metric, str) or metric not in allowed:
            errors.append(f"Metric {metric!r} is neither one of the 17 OOTB metrics nor declared in custom_metrics.")
    return errors


def _load_custom_metrics_module(metrics_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("temp_thelook_metrics", metrics_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load custom metrics module: {metrics_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _set_workspace_bq_client(workspace: AgentCliWorkspace, client: Any | None) -> None:
    if workspace.root_agent is None:
        return
    for tool in getattr(workspace.root_agent, "tools", ()):
        fn_globals = getattr(tool, "__globals__", None)
        if isinstance(fn_globals, dict) and callable(fn_globals.get("set_bigquery_client")):
            fn_globals["set_bigquery_client"](client)
            return


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l02_1_eval_"))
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
    """Stage 3: Validate eval schemas, verify 17 OOTB metrics, and score real Shape A runs."""
    _ = (prompts, cfg)
    try:
        eval_dir = workspace.project_dir / "tests" / "eval"
        dataset = json.loads((eval_dir / "datasets" / "thelook_eval_dataset.json").read_text(encoding="utf-8"))
        val_dataset = json.loads((eval_dir / "datasets" / "basic-dataset.json").read_text(encoding="utf-8"))
        mt_dataset = json.loads(
            (eval_dir / "datasets" / "thelook_multiturn_dataset.json").read_text(encoding="utf-8")
        )
        json_cfg = json.loads((eval_dir / "eval_config.json").read_text(encoding="utf-8"))
        yaml_cfg = yaml.safe_load((eval_dir / "eval_config.yaml").read_text(encoding="utf-8"))
        mt_yaml_cfg = yaml.safe_load((eval_dir / "eval_multiturn_config.yaml").read_text(encoding="utf-8"))

        ds_errors = (
            validate_eval_dataset(dataset)
            + validate_eval_dataset(val_dataset)
            + validate_eval_dataset(mt_dataset)
        )
        cfg_errors = (
            validate_eval_config(json_cfg, OOTB_EVAL_METRICS)
            + validate_eval_config(yaml_cfg, OOTB_EVAL_METRICS)
            + validate_eval_config(mt_yaml_cfg, OOTB_EVAL_METRICS)
        )
        if ds_errors or cfg_errors:
            raise RuntimeError(f"Eval validation failed: {ds_errors + cfg_errors}")

        cli_bin = Path(sys.executable).parent / "agents-cli"
        cli_cmd = str(cli_bin) if cli_bin.is_file() else shutil.which("agents-cli")
        cli_metrics_verified = 0
        if cli_cmd:
            res = await asyncio.to_thread(
                subprocess.run,
                [cli_cmd, "eval", "metric", "list"],
                cwd=workspace.project_dir,
                env=workspace.cli_env(),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if res.returncode == 0:
                cli_metrics_verified = sum(1 for m in OOTB_EVAL_METRICS if m in res.stdout)

        metrics_mod = _load_custom_metrics_module(eval_dir / "metrics.py")
        if offline:
            _set_workspace_bq_client(workspace, FakeBigQueryClient())

        runner = InMemoryRunner(app=workspace.adk_app)
        all_events: list[Any] = []
        case_scores: list[float] = []
        shape_a_cases = [c for c in dataset["eval_cases"] if "prompt" in c][:3]
        for idx, case in enumerate(shape_a_cases, start=1):
            sess_id = f"l02_1_case_{idx}"
            await runner.session_service.create_session(
                app_name=workspace.adk_app.name,
                user_id="evaluator",
                session_id=sess_id,
            )
            case_events: list[Any] = []
            msg = (
                types.Content.model_validate(case["prompt"])
                if isinstance(case["prompt"], dict)
                else types.Content(role="user", parts=[types.Part.from_text(text=_extract_prompt_text(case["prompt"]))])
            )
            async for event in runner.run_async(
                user_id="evaluator",
                session_id=sess_id,
                new_message=msg,
                run_config=run_config,
            ):
                case_events.append(event)
                all_events.append(event)
            case_final = extract_final_text(case_events)
            scored = metrics_mod.evaluate({"response": case_final, "reference": case.get("reference", {})})
            case_scores.append(float(scored["score"]))

        mean_score = round(sum(case_scores) / len(case_scores), 4) if case_scores else 0.0
        state = {
            "eval_cases_count": len(dataset["eval_cases"]),
            "shape_a_evaluated": len(case_scores),
            "ootb_metrics_verified": cli_metrics_verified,
            "measured_mean_kpi_score": mean_score,
        }
        return {"events": all_events, "state": state, "extra": {"case_scores": case_scores}}
    finally:
        _set_workspace_bq_client(workspace, None)
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Confirm malformed dataset (missing `eval_cases`) and unknown metric fail validation."""
    bind_live_model_locations(None, cfg)
    bad_dataset = {"cases": [{"input": "Top categories?"}]}
    bad_config = {"metrics_to_run": ["FINAL_RESPONSE_QUALITY", "unknown_legacy_metric"]}
    ds_errs = validate_eval_dataset(bad_dataset)
    cfg_errs = validate_eval_config(bad_config, OOTB_EVAL_METRICS)
    if not ds_errs or not cfg_errs:
        raise AssertionError("Break-it expected both dataset and metric validation failures.")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: rejected legacy dataset ({ds_errs[0]}) "
        f"and unknown metric ({cfg_errs[0]})."
    )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l02_1_eval_datasets_and_metrics",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Run Shape A TheLook evaluation cases."],
        owner_tag="lesson:agentcli:l02_1_eval_datasets_and_metrics",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
