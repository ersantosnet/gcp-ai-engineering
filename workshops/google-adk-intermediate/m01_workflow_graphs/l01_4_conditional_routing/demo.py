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
"""6-stage demo runner for Lesson l01_4: Conditional Routing & DEFAULT_ROUTE."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.workflow import DEFAULT_ROUTE, Edge, Workflow
from google.genai import types

if __package__:
    from .agent import (
        classify_kpi_anomaly,
        configure_clients,
        root_agent,
        warning_digest_agent,
    )
else:
    from agent import (
        classify_kpi_anomaly,
        configure_clients,
        root_agent,
        warning_digest_agent,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_4_conditional_routing"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Configure BigQuery client and return the conditional-routing Workflow."""
    cfg.apply_warning_free_env()
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return root_agent


async def run_routed_workflow(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute the routed workflow and expose `e.actions.route` in `extra['route_taken']`."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    routes = [
        ev.actions.route
        for ev in events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": events,
        "state": state,
        "extra": {"route_taken": routes[-1] if routes else "", "all_routes": routes},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Verify DEFAULT_ROUTE fallback on unmapped 'normal' route and invalid mixed DEFAULT_ROUTE list."""
    if offline:
        script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
        patch_agent_models(root_agent, ScriptedLlm(script_data=script_data))

    runner = InMemoryRunner(agent=root_agent, app_name="l01_4_default_route")
    await runner.session_service.create_session(
        app_name="l01_4_default_route", user_id="learner_01", session_id="fallback_s1"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="fallback_s1",
            new_message=types.Content(
                role="user",
                parts=[types.Part.from_text(text="Routine daily check: revenue steady +2%")],
            ),
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    routes = [
        ev.actions.route
        for ev in events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    authors = [ev.author for ev in events]
    assert routes == ["normal"], f"Expected unmapped route 'normal', got {routes}"
    assert "steady_state_agent" in authors, f"Expected DEFAULT_ROUTE -> steady_state_agent, got {authors}"

    mixed_err = ""
    try:
        Workflow(
            name="bad_mixed_default_route",
            edges=[
                ("START", classify_kpi_anomaly),
                Edge(
                    from_node=classify_kpi_anomaly,
                    to_node=warning_digest_agent,
                    route=[DEFAULT_ROUTE, "warning"],
                ),
            ],
        )
    except Exception as exc:
        mixed_err = f"{type(exc).__name__}: {exc}"

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified two ADK 2.15 routing invariants:\n"
        f"  1. Unmapped route `normal` fell through to `DEFAULT_ROUTE` -> `steady_state_agent`.\n"
        f"  2. Mixing `DEFAULT_ROUTE` in a route list raised -> {mixed_err}"
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["CRITICAL: TheLook revenue dropped 42% in Outerwear & Coats."],
        runner_fn=run_routed_workflow,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
