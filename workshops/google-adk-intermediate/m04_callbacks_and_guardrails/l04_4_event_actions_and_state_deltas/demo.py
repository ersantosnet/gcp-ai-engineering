# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l04_4_event_actions_and_state_deltas."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models

if __package__:
    from .agent import escalate_kpi_anomaly, root_agent
else:
    from agent import escalate_kpi_anomaly, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l04_4_event_actions_and_state_deltas"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Apply warning-free env and return `root_agent`."""
    cfg.apply_warning_free_env()
    return root_agent


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Turn 1 (skip_summarization=True + state_delta) and Turn 2 (confirm state text)."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    all_events: list[Any] = []
    turn1_events: list[Any] = []

    for idx, prompt in enumerate(prompts):
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=run_config,
        ):
            all_events.append(ev)
            if idx == 0:
                turn1_events.append(ev)

    saw_skip = any(
        bool(getattr(getattr(e, "actions", None), "skip_summarization", False))
        for e in turn1_events
    )
    saw_delta = any(
        "last_kpi_category" in (getattr(getattr(e, "actions", None), "state_delta", None) or {})
        for e in turn1_events
    )
    if offline and (not saw_skip or not saw_delta):
        raise AssertionError(
            f"Expected skip_summarization=True and state_delta on Turn 1; "
            f"saw_skip={saw_skip}, saw_delta={saw_delta}"
        )

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": all_events,
        "state": state,
        "extra": {
            "turn1_events_count": len(turn1_events),
            "saw_skip_summarization": saw_skip,
            "saw_state_delta": saw_delta,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: trigger EventActions.escalate=True and inspect event.actions."""
    probe_agent = LlmAgent(
        name="thelook_escalate_probe",
        model=cfg.gemini_model,
        instruction="ROLE:ESCALATE_PROBE Call escalate_kpi_anomaly for daily_revenue drop 42.5.",
        tools=[escalate_kpi_anomaly],
    )
    if offline:
        patch_agent_models(
            probe_agent,
            ScriptedLlm(
                script_data={
                    "turns": [
                        {
                            "function_call": {
                                "name": "escalate_kpi_anomaly",
                                "args": {"metric_name": "daily_revenue", "drop_pct": 42.5},
                            }
                        },
                        {
                            "text": "[offline] Escalated daily_revenue drop (42.5%) via EventActions.escalate."
                        },
                    ]
                }
            ),
        )
    else:
        bind_live_model_locations(probe_agent, cfg)
    runner = InMemoryRunner(agent=probe_agent, app_name=f"{LESSON_NAME}_break_it")
    await runner.session_service.create_session(
        app_name=f"{LESSON_NAME}_break_it", user_id="op_01", session_id="esc_01"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="op_01",
            session_id="esc_01",
            new_message=types.Content(
                role="user",
                parts=[types.Part.from_text(text="Escalate a 42.5% drop in daily_revenue.")],
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    sess = await runner.session_service.get_session(
        app_name=f"{LESSON_NAME}_break_it", user_id="op_01", session_id="esc_01"
    )
    state = dict(getattr(sess, "state", None) or {})
    saw_escalate = any(
        bool(getattr(getattr(e, "actions", None), "escalate", False)) for e in events
    )
    if not saw_escalate or not state.get("anomaly_escalated"):
        raise AssertionError(
            f"Expected escalate=True and anomaly_escalated=True; saw_escalate={saw_escalate}, state={state!r}"
        )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: event.actions.escalate=True committed "
        f"(anomaly_escalated={state['anomaly_escalated']}, metric={state.get('escalated_metric')})."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Fetch the raw KPI snapshot for Outerwear & Coats.",
            "Confirm which category snapshot is now stored in session state.",
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
