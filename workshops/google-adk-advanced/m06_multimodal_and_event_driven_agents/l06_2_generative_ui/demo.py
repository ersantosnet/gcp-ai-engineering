# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l06_2: Generative UI with ADK 2.15 UiWidget (`provider='mcp'`)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.events.ui_widget import UiWidget
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import ValidationError

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
OWNER_TAG = "l06_2_generative_ui"
PROMPTS = (
    "Render an interactive KPI widget card for Outerwear & Coats in TheLook.",
)


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return a clean copy of `root_agent`."""
    return root_agent.model_copy(deep=True)


async def run_widget_inspection(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run turn, inspect `event.actions.render_ui_widgets`, and serialize MCP UiWidget payload."""
    runner = InMemoryRunner(agent=target, app_name="l06_2_generative_ui")
    user_id, session_id = "ui_analyst_01", "ui_sess_01"
    await runner.session_service.create_session(app_name="l06_2_generative_ui", user_id=user_id, session_id=session_id)

    events: list[Any] = []
    widgets: list[UiWidget] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id=user_id, session_id=session_id, new_message=msg, run_config=run_config
        ):
            events.append(ev)
            rendered = getattr(getattr(ev, "actions", None), "render_ui_widgets", None) or []
            widgets.extend(rendered)

    assert widgets, "Expected at least one UiWidget in event.actions.render_ui_widgets."
    w = widgets[0]
    assert w.provider == "mcp", f"Expected provider='mcp', got {w.provider!r}"
    assert str(w.payload.get("resource_uri", "")).startswith("ui://")
    serialized = json.dumps(w.model_dump(by_alias=True), sort_keys=True)
    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}Rendered UiWidget JSON: {serialized}")

    session = await runner.session_service.get_session(app_name="l06_2_generative_ui", user_id=user_id, session_id=session_id)
    state = dict(getattr(session, "state", None) or {})
    state["rendered_widget_count"] = len(widgets)
    return {"events": events, "state": state, "extra": {"widget_provider": w.provider}}


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify duplicate widget ID raises ValueError and extra fields fail UiWidget extra='forbid'."""
    from google.adk.agents.invocation_context import InvocationContext
    from google.adk.events import EventActions
    from google.adk.sessions import InMemorySessionService
    from google.adk.tools.tool_context import ToolContext

    prefix = "[offline] " if offline else "[live] "
    svc = InMemorySessionService()
    sess = await svc.create_session(app_name="dup_check", user_id="u1", session_id="s1")
    ictx = InvocationContext(
        invocation_id="inv_dup",
        agent=root_agent,
        session=sess,
        session_service=svc,
    )
    tctx = ToolContext(invocation_context=ictx, event_actions=EventActions())
    w1 = UiWidget(id="dup-kpi", provider="mcp", payload={"resource_uri": "ui://thelook/kpi-card"})
    tctx.render_ui_widget(w1)
    dup_err = ""
    try:
        tctx.render_ui_widget(w1)
    except ValueError as exc:
        dup_err = str(exc)
    assert "already exists" in dup_err, f"Expected duplicate ID ValueError, got {dup_err!r}"

    extra_err = ""
    try:
        UiWidget(id="x", provider="mcp", payload={}, extra_field=1)  # type: ignore[call-arg]
    except ValidationError as exc:
        extra_err = f"{exc.error_count()} validation error"
    assert extra_err, "Expected Pydantic ValidationError for UiWidget(extra_field=1)."

    return f"{prefix}Break-It PASS: duplicate widget ID rejected ({dup_err}); extra_field rejected ({extra_err})."


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l06_2_generative_ui",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        runner_fn=run_widget_inspection,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
