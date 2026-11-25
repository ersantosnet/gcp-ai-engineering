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
"""6-stage demo runner for Lesson l01_2: Durable Resumable Graphs Across Process Restarts."""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.offline import ScriptedLlm, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner, Runner
from google.adk.sessions import DatabaseSessionService
from google.adk.workflow import FunctionNode, Workflow
from google.genai import types

if __package__:
    from .agent import INTERRUPT_ID, app, backfill_approval_gate, route_ops
else:
    from agent import INTERRUPT_ID, app, backfill_approval_gate, route_ops

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l01_2_durable_resumable_graphs"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the resumable ADK App."""
    cfg.apply_warning_free_env()
    return app


def _find_request_input_call(events: Sequence[Any]) -> tuple[str | None, str | None]:
    """Locate `adk_request_input` via public `event.get_function_calls()` (zero private imports)."""
    for ev in events:
        for fc in ev.get_function_calls():
            if fc.name == "adk_request_input":
                return str(fc.id or INTERRUPT_ID), str(getattr(ev, "invocation_id", ""))
    return None, None


async def _dispose_db_service(svc: DatabaseSessionService) -> None:
    """Close SQLAlchemy async engine handles cleanly before tempdir teardown."""
    engine = getattr(svc, "db_engine", None)
    if engine is not None:
        await engine.dispose()


async def run_durable_restart_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Suspend Workflow in Process 1, destroy Runner #1, and resume in fresh Process 2."""
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    prompt = prompts[0] if prompts else "Backfill 90 days of thelook_ecommerce order_items partitions."
    user_id = "dataops_lead"
    session_id = "durable_restart_s1"

    with tempfile.TemporaryDirectory(prefix="adk_l01_2_") as tmpdir:
        db_url = f"sqlite+aiosqlite:///{Path(tmpdir) / 'durable_sessions.db'}"

        # --- Process 1: Runner #1 classifies and suspends on RequestInput ---
        svc1 = DatabaseSessionService(db_url=db_url)
        try:
            runner1 = Runner(app=target, session_service=svc1)
            await svc1.create_session(app_name=target.name, user_id=user_id, session_id=session_id)
            p1_events = [
                ev
                async for ev in runner1.run_async(
                    user_id=user_id,
                    session_id=session_id,
                    new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
                    run_config=effective_run_config,
                )
            ]
        finally:
            await _dispose_db_service(svc1)

        req_fc_id, suspended_inv_id = _find_request_input_call(p1_events)
        assert req_fc_id and suspended_inv_id, (
            f"Expected adk_request_input suspension in Process 1, got {len(p1_events)} event(s)."
        )

        # --- Process 2: Brand-new DatabaseSessionService + Runner #2 on the same SQLite DB ---
        svc2 = DatabaseSessionService(db_url=db_url)
        try:
            runner2 = Runner(app=target, session_service=svc2)
            resume_msg = types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=req_fc_id,
                            name="adk_request_input",
                            response={"result": "APPROVE"},
                        )
                    )
                ],
            )
            p2_events = [
                ev
                async for ev in runner2.run_async(
                    user_id=user_id,
                    session_id=session_id,
                    invocation_id=suspended_inv_id,
                    new_message=resume_msg,
                    run_config=effective_run_config,
                )
            ]
            session = await svc2.get_session(
                app_name=target.name, user_id=user_id, session_id=session_id
            )
            state = dict(getattr(session, "state", None) or {})
        finally:
            await _dispose_db_service(svc2)

    p2_authors = {str(getattr(ev, "author", "")) for ev in p2_events}
    assert "thelook_ops_classifier" not in p2_authors, (
        f"Classifier must NOT re-run after durable checkpoint resume; Process 2 authors={p2_authors}"
    )
    final_events = [ev for ev in p2_events if ev.is_final_response()]
    assert final_events, "Expected final response event in Process 2."
    return {
        "events": p1_events + p2_events,
        "state": state,
        "extra": {
            "suspended_invocation_id": suspended_inv_id,
            "classifier_skipped_on_resume": "thelook_ops_classifier" not in p2_authors,
        },
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate why resumability fails when is_resumable=False or storage is in-memory."""
    probe_classifier = LlmAgent(
        name="probe_ops_classifier",
        model=cfg.gemini_model,
        instruction='Reply strictly with "SCHEMA_BACKFILL".',
        output_key="ops_route",
    )
    probe_wf = Workflow(
        name="non_resumable_ops_wf",
        edges=[
            ("START", probe_classifier, route_ops),
            (
                route_ops,
                {
                    "SCHEMA_BACKFILL": FunctionNode(
                        func=backfill_approval_gate,
                        rerun_on_resume=True,
                    ),
                },
            ),
        ],
    )
    non_resumable_app = App(
        name="non_resumable_probe_app",
        root_agent=probe_wf,
        resumability_config=ResumabilityConfig(is_resumable=False),
    )
    if offline:
        patch_agent_models(
            non_resumable_app,
            ScriptedLlm(script_data={"turns": [{"text": "SCHEMA_BACKFILL"}]}),
        )
    else:
        bind_live_model_locations(non_resumable_app, cfg)

    runner_a = InMemoryRunner(app=non_resumable_app)
    await runner_a.session_service.create_session(
        app_name=non_resumable_app.name, user_id="op_01", session_id="lost_s1"
    )
    caught = ""
    try:
        async for _ev in runner_a.run_async(
            user_id="op_01",
            session_id="lost_s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Backfill 90 days.")]
            ),
            run_config=RunConfig(max_llm_calls=6),
        ):
            pass
    except (RuntimeError, ValueError, TypeError, AssertionError, LookupError, AttributeError) as exc:
        caught = f"{type(exc).__name__}: {exc}"

    # Also verify a fresh InMemoryRunner after restart has zero knowledge of session `lost_s1`
    runner_b = InMemoryRunner(app=non_resumable_app)
    restarted_session = await runner_b.session_service.get_session(
        app_name=non_resumable_app.name, user_id="op_01", session_id="lost_s1"
    )
    assert restarted_session is None, "Fresh InMemorySessionService must not retain prior sessions."

    prefix = "[offline] " if offline else "[live] "
    detail = caught or "resumption disabled (non-resumable app cannot checkpoint interrupt)"
    return (
        f"{prefix}Break-It verified durable checkpoint requirements:\n"
        f"  1. `ResumabilityConfig(is_resumable=False)` outcome -> {detail}\n"
        f"  2. Fresh `InMemoryRunner` after restart sees session=`{restarted_session}` (state lost).\n"
        "  Fix: pair `ResumabilityConfig(is_resumable=True)` with `DatabaseSessionService` or `VertexAiSessionService`."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Backfill 90 days of thelook_ecommerce order_items partitions."],
        runner_fn=run_durable_restart_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
