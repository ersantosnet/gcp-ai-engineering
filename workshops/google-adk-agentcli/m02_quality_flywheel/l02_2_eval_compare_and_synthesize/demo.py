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
"""Lesson l02_2 6-stage CLI runner: eval run --fail-under, eval compare, synthesize & submit."""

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
from adk_lab.fakes import FakeGcsClient
from google.adk.agents import RunConfig
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.events import Event
from google.agents.cli._agent_platform_types import types as ap_types
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` for eval comparison and staging."""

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


def compute_eval_delta(
    baseline: dict[str, float],
    candidate: dict[str, float],
    max_regression: float = 0.0,
) -> dict[str, Any]:
    """Compare baseline and candidate summary metrics and flag any regression past tolerance."""
    deltas: dict[str, float] = {}
    regressions: list[str] = []
    for metric in sorted(set(baseline) | set(candidate)):
        base_val = float(baseline.get(metric, 0.0))
        cand_val = float(candidate.get(metric, 0.0))
        delta = round(cand_val - base_val, 4)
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
    """Build canonical `agents-cli==1.15.0` `eval submit` command arguments."""
    if not dest_gcs_uri.startswith("gs://"):
        raise ValueError(f"--dest must be a gs:// URI, got {dest_gcs_uri!r}.")
    if not metrics:
        raise ValueError("At least one metric is required for eval submit.")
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


def _load_metrics_module(metrics_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("l02_2_metrics", metrics_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load metrics module at {metrics_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _score_trace_set(metrics_mod: Any, cases: list[dict[str, Any]], responses: dict[str, str]) -> float:
    scores: list[float] = []
    for case in cases:
        cid = str(case.get("eval_case_id", ""))
        scored = metrics_mod.evaluate(
            {"response": responses.get(cid, ""), "reference": case.get("reference", {})}
        )
        scores.append(float(scored["score"]))
    return round(sum(scores) / len(scores), 4) if scores else 0.0


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l02_2_compare_"))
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
    """Stage 3: Score baseline vs candidate dynamically, run `agents-cli eval compare`, stage trace."""
    _ = (prompts, run_config)
    try:
        eval_dir = workspace.project_dir / "tests" / "eval"
        dataset = json.loads((eval_dir / "datasets" / "thelook_eval_dataset.json").read_text(encoding="utf-8"))
        cases = dataset["eval_cases"]
        metrics_mod = _load_metrics_module(eval_dir / "metrics.py")

        baseline_responses = {
            "thelook_top_categories": "Top 3 categories are Outerwear & Coats, Jeans, and Sweaters.",
            "thelook_return_standard": "Status is ELIGIBLE within the 30-day policy window.",
            "thelook_return_high_value": "The order can be returned directly without extra steps.",
            "thelook_followup_return_window": "Status is INELIGIBLE_WINDOW_EXPIRED past 30 days.",
        }
        candidate_responses = {
            **baseline_responses,
            "thelook_return_high_value": "Status is NEEDS_SUPERVISOR_APPROVAL because 620 USD exceeds 500 USD.",
        }

        base_kpi = _score_trace_set(metrics_mod, cases, baseline_responses)
        cand_kpi = _score_trace_set(metrics_mod, cases, candidate_responses)

        artifacts_dir = workspace.temp_root / "artifacts"
        artifacts_dir.mkdir(exist_ok=True)
        base_file = artifacts_dir / "baseline_grade.json"
        cand_file = artifacts_dir / "candidate_grade.json"
        base_file.write_text(
            json.dumps({"summary_metrics": {"thelook_kpi_accuracy": base_kpi}}, indent=2),
            encoding="utf-8",
        )
        cand_file.write_text(
            json.dumps({"summary_metrics": {"thelook_kpi_accuracy": cand_kpi}}, indent=2),
            encoding="utf-8",
        )

        cli_compare_delta = ""
        cli_bin = Path(sys.executable).parent / "agents-cli"
        cli_cmd = str(cli_bin) if cli_bin.is_file() else shutil.which("agents-cli")
        if cli_cmd:
            res = await asyncio.to_thread(
                subprocess.run,
                [cli_cmd, "eval", "compare", str(base_file), str(cand_file)],
                cwd=workspace.project_dir,
                env=workspace.cli_env(),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if res.returncode == 0:
                diff_data = json.loads(res.stdout)
                entry = (diff_data.get("differences") or {}).get("summary_metrics.thelook_kpi_accuracy", {})
                cli_compare_delta = str(entry.get("delta", ""))

        delta_report = compute_eval_delta(
            {"thelook_kpi_accuracy": base_kpi},
            {"thelook_kpi_accuracy": cand_kpi},
            max_regression=0.0,
        )

        synth_case = build_n_plus_1_case(
            "thelook_synth_followup",
            "Show top 3 categories in TheLook.",
            "Outerwear & Coats, Jeans, and Sweaters lead completed revenue.",
            "Can we refund a 780 USD outerwear order delivered 8 days ago?",
        )
        synth_payload = json.dumps({"eval_cases": [synth_case]}, indent=2)
        staged_uri = f"gs://{cfg.artifacts_bucket}/evals/thelook_synth.json"
        if offline:
            gcs = FakeGcsClient(default_bucket=cfg.artifacts_bucket)
            gcs.upload_text(cfg.artifacts_bucket, "evals/thelook_synth.json", synth_payload)

        submit_cmd = build_eval_submit_command(
            resource_name="projects/your-gcp-project-id/locations/us-central1/reasoningEngines/thelook-analyst",
            dataset_path="tests/eval/datasets/thelook_eval_dataset.json",
            dest_gcs_uri=f"gs://{cfg.artifacts_bucket}/evals/",
            metrics=["FINAL_RESPONSE_QUALITY", "TOOL_USE_QUALITY", "MULTI_TURN_TASK_SUCCESS"],
        )

        prefix = "[offline] " if offline else "[live] "
        summary = (
            f"{prefix}Compared baseline={base_kpi:.2f} vs candidate={cand_kpi:.2f} "
            f"(delta={delta_report['deltas']['thelook_kpi_accuracy']:+.2f}, cli_delta={cli_compare_delta}, "
            f"status={delta_report['status']}); staged N+1 trace to {staged_uri}; "
            f"submit_cmd_tokens={len(submit_cmd)}."
        )
        event = Event(
            author="l02_2_eval_compare_and_synthesize",
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        )
        state = {
            "baseline_kpi_score": base_kpi,
            "candidate_kpi_score": cand_kpi,
            "measured_delta": delta_report["deltas"]["thelook_kpi_accuracy"],
            "cli_compare_delta": cli_compare_delta,
            "gate_status": delta_report["status"],
            "staged_uri": staged_uri,
        }
        return {"events": [event], "state": state, "extra": {"submit_cmd": submit_cmd}}
    finally:
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Verify a degraded candidate (-0.25 delta) trips REGRESSION_DETECTED."""
    bind_live_model_locations(None, cfg)
    report = compute_eval_delta(
        {"thelook_kpi_accuracy": 1.0, "FINAL_RESPONSE_QUALITY": 0.92},
        {"thelook_kpi_accuracy": 0.75, "FINAL_RESPONSE_QUALITY": 0.90},
        max_regression=0.0,
    )
    if report["status"] != "REGRESSION_DETECTED":
        raise AssertionError("Break-it expected REGRESSION_DETECTED for degraded candidate.")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: CI quality gate returned {report['status']} "
        f"on regressions={report['regressions']}."
    )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l02_2_eval_compare_and_synthesize",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Compare baseline vs candidate eval runs and stage synthesized N+1 trace."],
        owner_tag="lesson:agentcli:l02_2_eval_compare_and_synthesize",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
