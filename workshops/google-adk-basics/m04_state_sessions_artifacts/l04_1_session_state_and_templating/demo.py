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
"""Lesson l04_1 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.utils.instructions_utils import inject_session_state
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l04_1_session_state_and_templating"
USER_ID = "analyst_elena"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_scoped_state_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Verify state scopes across two sessions and contrast stale vs fresh `get_session()`."""
    _ = (cfg, offline)
    session_service = InMemorySessionService()
    runner = Runner(app_name=APP_NAME, agent=target, session_service=session_service)

    s1_initial = await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="session_1",
        state={
            "user_name": "Elena",
            "preferred_category": "Jeans",
            "user:currency": "USD",
            "app:thelook_dataset": lesson_agent.THELOOK_DATASET,
        },
    )

    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for event in runner.run_async(
            user_id=USER_ID,
            session_id="session_1",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(event)

    s1_fresh = await session_service.get_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="session_1",
    )
    assert s1_fresh is not None
    print(
        "Stale create_session snapshot preferred_category="
        f"{s1_initial.state.get('preferred_category')!r} vs "
        f"fresh get_session preferred_category={s1_fresh.state.get('preferred_category')!r}"
    )
    assert "temp:last_filter_category" not in s1_fresh.state, "temp: keys must not persist"

    s2 = await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="session_2",
        state={"user_name": "Elena"},
    )
    assert s2.state.get("user:preferred_category") == s1_fresh.state.get("user:preferred_category")
    assert s2.state.get("app:thelook_dataset") == lesson_agent.THELOOK_DATASET
    assert "preferred_category" not in s2.state, "session-scoped key must not leak to session_2"

    print(
        "Cross-session check passed: session_2 inherited "
        f"user:preferred_category={s2.state.get('user:preferred_category')!r} and "
        f"app:thelook_dataset={s2.state.get('app:thelook_dataset')!r}"
    )
    return {"events": events, "state": dict(s1_fresh.state), "extra": {"session_2_state": dict(s2.state)}}


async def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove unguarded `{missing_key}` raises KeyError while `{missing_key?}` resolves safely."""
    _ = (cfg, offline)
    svc = InMemorySessionService()
    empty_session = await svc.create_session(
        app_name=APP_NAME,
        user_id="cold_user",
        session_id="cold_session",
    )
    inv_ctx = InvocationContext(
        invocation_id="inv_break_it",
        agent=lesson_agent.root_agent,
        session=empty_session,
        session_service=svc,
    )
    ro_ctx = ReadonlyContext(inv_ctx)

    safe_rendered = await inject_session_state("Hello {user_name?} ({preferred_category?})", ro_ctx)
    try:
        await inject_session_state("Hello {user_name}", ro_ctx)
    except KeyError as exc:
        return (
            f"Expected KeyError caught on unguarded '{{user_name}}': {exc}; "
            f"optional '{{user_name?}}' rendered cleanly as {safe_rendered!r}."
        )
    raise AssertionError("Expected KeyError for unguarded missing template key")


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Switch my focus category to Outerwear & Coats and currency to EUR."],
        owner_tag="basics:l04_1",
        runner_fn=run_scoped_state_turns,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
