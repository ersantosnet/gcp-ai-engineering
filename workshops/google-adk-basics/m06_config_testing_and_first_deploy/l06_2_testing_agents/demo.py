#!/usr/bin/env python3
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
"""Lesson l06_2 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.evaluation.eval_set import EvalSet

from adk_lab.config import AdkLabConfig
from adk_lab.demo import evaluate_expectations, run_lesson_demo

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l06_2_testing_agents"
EVAL_SET_PATH = LESSON_DIR / "eval_set.json"
ADK_TEST_JSON_PATH = LESSON_DIR / "tests" / "smoke_thelook.json"


def validate_testing_fixtures() -> dict[str, Any]:
    """Validate `eval_set.json` against ADK 2.15 `EvalSet` and check `tests/smoke_thelook.json`."""
    eval_raw = json.loads(EVAL_SET_PATH.read_text(encoding="utf-8"))
    parsed_eval = EvalSet.model_validate(eval_raw)
    assert parsed_eval.eval_set_id == "thelook_margin_smoke"
    assert len(parsed_eval.eval_cases) >= 1

    smoke_raw = json.loads(ADK_TEST_JSON_PATH.read_text(encoding="utf-8"))
    events = smoke_raw.get("events", [])
    assert isinstance(events, list) and len(events) >= 3
    assert events[0]["author"] == "user"
    return {
        "eval_set_id": parsed_eval.eval_set_id,
        "eval_cases": len(parsed_eval.eval_cases),
        "smoke_events": len(events),
    }


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    summary = validate_testing_fixtures()
    print(f"Validated ADK 2.15 EvalSet + adk test JSON fixtures: {summary}")
    return lesson_agent.root_agent


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove `evaluate_expectations` catches missing tool calls so CI never silently passes."""
    _ = (cfg, offline)
    failures = evaluate_expectations(
        {"tools_called": ["nonexistent_tool"], "state_equals": {"last_margin_pct": 99.9}},
        events=[],
        final_text="missing",
        state={"last_margin_pct": 43.0},
    )
    assert len(failures) == 2, f"Expected 2 contract failures, got {failures}"
    return f"Confirmed contract verifier rejects silent false PASS ({len(failures)} failures caught): {failures[0]}"


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Compute gross margin for Outerwear & Coats with $184,250.00 revenue and $105,022.50 cost."
        ],
        owner_tag="basics:l06_2",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
