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
"""6-stage demo runner for Lesson l02_2: Retries, Timeouts, Error Routes & Tool Reflection."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import RunConfig
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import NodeTimeoutError, Workflow, node
from google.genai import types

if __package__:
    from .agent import (
        _RETRY_STATE,
        app,
        configure_clients,
        reset_retry_state,
        root_agent,
    )
else:
    from agent import (
        _RETRY_STATE,
        app,
        configure_clients,
        reset_retry_state,
        root_agent,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_2_retries_timeouts_and_errors"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Reset retry counters, configure BigQuery client, and return App with ReflectAndRetryToolPlugin."""
    cfg.apply_warning_free_env()
    reset_retry_state(fail_first_node=True)
    configure_clients(bq_client=FakeBigQueryClient(project=cfg.project_id) if offline else None)
    return app


async def run_resilient_app(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute the App and verify both node RetryConfig recovery and tool reflection retry."""
    reset_retry_state(fail_first_node=True)
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="learner_01", session_id="session_01"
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
        app_name=target.name, user_id="learner_01", session_id="session_01"
    )
    state = dict(getattr(session, "state", None) or {})
    assert state.get("extract_attempts") == 2, f"Expected 2 node attempts, got {state}"
    if offline:
        assert _RETRY_STATE["tool_attempts"] == 2, f"Expected 2 tool attempts, got {_RETRY_STATE}"
    return {
        "events": events,
        "state": state,
        "extra": {
            "route_taken": routes[-1] if routes else "",
            "tool_attempts": int(_RETRY_STATE["tool_attempts"]),
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Verify NodeTimeoutError subclassing Exception and deterministic 'error' fallback route."""

    @node(timeout=0.03)
    async def slow_node(node_input: str) -> Event:
        await asyncio.sleep(0.2)
        return Event(output="never reached")

    timeout_wf = Workflow(name="timeout_probe_wf", edges=[("START", slow_node)])
    t_runner = InMemoryRunner(agent=timeout_wf, app_name="l02_2_timeout_probe")
    await t_runner.session_service.create_session(
        app_name="l02_2_timeout_probe", user_id="learner", session_id="t1"
    )
    timeout_err = ""
    try:
        async for _ in t_runner.run_async(
            user_id="learner",
            session_id="t1",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="run")]),
        ):
            pass
    except NodeTimeoutError as exc:
        timeout_err = f"{type(exc).__name__} (issubclass Exception={issubclass(type(exc), Exception)}): {exc}"

    reset_retry_state(fail_first_node=False)
    err_runner = InMemoryRunner(agent=root_agent, app_name="l02_2_error_route")
    await err_runner.session_service.create_session(
        app_name="l02_2_error_route", user_id="learner", session_id="e1"
    )
    err_events = [
        ev
        async for ev in err_runner.run_async(
            user_id="learner",
            session_id="e1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="corrupt payload for Outerwear")]
            ),
        )
    ]
    err_routes = [
        ev.actions.route
        for ev in err_events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    err_session = await err_runner.session_service.get_session(
        app_name="l02_2_error_route", user_id="learner", session_id="e1"
    )
    err_state = dict(err_session.state or {})
    assert err_routes == ["error"], f"Expected ['error'], got {err_routes}"
    assert err_state.get("degraded_fallback") is True

    prefix = "[offline] " if offline else ""
    return (
        f"{prefix}Break-It verified two ADK 2.15 failure controls:\n"
        f"  1. 0.03s timeout caught -> {timeout_err}\n"
        f"  2. Corrupt payload routed deterministically via `error` -> `degrade_to_cached_kpi` "
        f"(degraded_fallback={err_state.get('degraded_fallback')})."
    )


def main(argv: list[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Report TheLook revenue for Outerwear & Coats."],
        runner_fn=run_resilient_app,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
