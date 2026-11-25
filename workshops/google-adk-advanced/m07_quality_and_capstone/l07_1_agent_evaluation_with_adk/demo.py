# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l07_1: Real ADK 2.15 AgentEvaluator.evaluate_eval_set (multi-run)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_set import EvalSet
from google.adk.events import Event
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
EVALSET_PATH = LESSON_DIR / "thelook_eval.evalset.json"
EVAL_CONFIG_PATH = LESSON_DIR / "eval_config.json"
RUBRICS_CONFIG_PATH = LESSON_DIR / "eval_config_rubrics.json"
OWNER_TAG = "l07_1_agent_eval"
PROMPTS = ("Evaluate thelook_eval_target_agent across thelook_eval.evalset.json (num_runs=2).",)


def _load_eval_artifacts() -> tuple[EvalSet, EvalConfig, EvalConfig]:
    eval_set = EvalSet.model_validate_json(EVALSET_PATH.read_text(encoding="utf-8"))
    eval_cfg = EvalConfig.model_validate_json(EVAL_CONFIG_PATH.read_text(encoding="utf-8"))
    rubric_cfg = EvalConfig.model_validate_json(RUBRICS_CONFIG_PATH.read_text(encoding="utf-8"))
    return eval_set, eval_cfg, rubric_cfg


class _EvalScriptedLlm(ScriptedLlm):
    """Order-independent ScriptedLlm for ADK LocalEvalService (`asyncio.as_completed`)."""

    def _select_turn_spec(self, llm_request: Any) -> dict[str, Any] | None:
        user_text = ""
        has_tool_resp = False
        for content in llm_request.contents or []:
            for part in content.parts or []:
                if getattr(part, "function_response", None) is not None:
                    has_tool_resp = True
                if getattr(part, "text", None) and content.role == "user":
                    user_text = str(part.text)
        routes = self.script_data.get("routes", {})
        for needle, pair in routes.items():
            if needle.lower() in user_text.lower():
                return dict(pair["after_tool"] if has_tool_resp else pair["first_turn"])
        return super()._select_turn_spec(llm_request)


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return a clean copy of the evaluated agent."""
    return root_agent.model_copy(deep=True)


async def run_agent_evaluator(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute real ADK 2.15 `AgentEvaluator.evaluate_eval_set(..., num_runs=2)`."""
    eval_set, eval_cfg, rubric_cfg = _load_eval_artifacts()
    assert "rubric_based_final_response_quality_v1" in rubric_cfg.criteria
    if offline:
        script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
        patch_agent_models(target, _EvalScriptedLlm(script_data=script_data))

    eval_app = App(name="l07_1_agent_evaluation_with_adk", root_agent=target)
    await AgentEvaluator.evaluate_eval_set(
        agent_module=eval_app,
        eval_set=eval_set,
        eval_config=eval_cfg,
        num_runs=2,
        print_detailed_results=True,
        parallelism=1,
    )
    prefix = "[offline] " if offline else "[live] "
    summary = (
        f"{prefix}AgentEvaluator.evaluate_eval_set PASSED across {len(eval_set.eval_cases)} cases x 2 runs "
        f"(criteria={sorted(eval_cfg.criteria.keys())}; live rubrics validated={sorted(rubric_cfg.criteria.keys())})."
    )
    synthetic_event = Event(
        author=target.name,
        content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
    )
    return {
        "events": [synthetic_event],
        "state": {"eval_cases_passed": len(eval_set.eval_cases), "num_runs": 2, "evaluator": "AgentEvaluator"},
        "extra": {"eval_passed": True},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove AgentEvaluator raises AssertionError on an intentional tool-trajectory regression."""
    prefix = "[offline] " if offline else "[live] "
    raw = json.loads(EVALSET_PATH.read_text(encoding="utf-8"))
    bad_case = raw["eval_cases"][0]
    bad_case["eval_id"] = "case_regression_wrong_tool"
    bad_case["conversation"][0]["intermediate_data"]["tool_uses"] = [
        {"name": "wrong_tool_name", "args": {"category": "Outerwear & Coats"}}
    ]
    bad_eval_set = EvalSet.model_validate(
        {"eval_set_id": "thelook_regression_check", "eval_cases": [bad_case]}
    )
    bad_cfg = EvalConfig.model_validate({"criteria": {"tool_trajectory_avg_score": 1.0}})

    candidate = root_agent.model_copy(deep=True)
    if offline:
        patch_agent_models(
            candidate,
            ScriptedLlm(
                script_data={
                    "turns": [
                        {"function_call": {"name": "get_thelook_category_kpis", "args": {"category": "Outerwear & Coats"}}},
                        {"text": "[offline] Outerwear & Coats generated $184,250.00 across 1,420 orders in TheLook."},
                    ]
                }
            ),
        )
    else:
        bind_live_model_locations(candidate, cfg)

    candidate_app = App(name="l07_1_break_it_eval", root_agent=candidate)
    try:
        await AgentEvaluator.evaluate_eval_set(
            agent_module=candidate_app,
            eval_set=bad_eval_set,
            eval_config=bad_cfg,
            num_runs=1,
            print_detailed_results=False,
            parallelism=1,
        )
    except AssertionError as exc:
        return f"{prefix}Break-It PASS: AgentEvaluator caught trajectory regression (AssertionError: {str(exc)[:140]})."
    raise AssertionError("Expected AgentEvaluator to fail with AssertionError on wrong_tool_name regression.")


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l07_1_agent_evaluation_with_adk",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        runner_fn=run_agent_evaluator,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
