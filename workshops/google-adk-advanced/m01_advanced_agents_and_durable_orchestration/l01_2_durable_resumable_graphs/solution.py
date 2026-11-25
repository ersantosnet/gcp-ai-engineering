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
"""Reference solution for Lesson l01_2: Cross-Process Durable Workflow Resumption."""

from __future__ import annotations

import argparse
import asyncio
import sys
import tempfile
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.events import extract_final_text
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from google.adk.agents import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

if __package__:
    from .agent import INTERRUPT_ID, app
else:
    from agent import INTERRUPT_ID, app


async def _dispose(svc: DatabaseSessionService) -> None:
    engine = getattr(svc, "db_engine", None)
    if engine is not None:
        await engine.dispose()


async def resume_durable_workflow(
    db_url: str,
    invocation_id: str,
    interrupt_id: str,
    decision: str,
    *,
    user_id: str = "dataops_lead",
    session_id: str = "exercise_s1",
) -> dict[str, Any]:
    """Resume a suspended workflow invocation from a fresh DatabaseSessionService process."""
    svc = DatabaseSessionService(db_url=db_url)
    try:
        runner = Runner(app=app, session_service=svc)
        resume_msg = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=interrupt_id,
                        name="adk_request_input",
                        response={"result": decision},
                    )
                )
            ],
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                invocation_id=invocation_id,
                new_message=resume_msg,
                run_config=RunConfig(max_llm_calls=8),
            )
        ]
        sess = await svc.get_session(app_name=app.name, user_id=user_id, session_id=session_id)
        state = dict(getattr(sess, "state", None) or {})
        authors = [str(getattr(ev, "author", "")) for ev in events]
        return {
            "final_text": extract_final_text(events),
            "state": state,
            "authors": authors,
        }
    finally:
        await _dispose(svc)


async def _run_cycle(decision: str) -> dict[str, Any]:
    patch_agent_models(app, ScriptedLlm(script_data={"turns": [{"text": "SCHEMA_BACKFILL"}]}))
    with tempfile.TemporaryDirectory(prefix=f"adk_l01_2_sol_{decision.lower()}_") as tmpdir:
        db_url = f"sqlite+aiosqlite:///{Path(tmpdir) / 'sol_durable.db'}"
        svc1 = DatabaseSessionService(db_url=db_url)
        try:
            runner1 = Runner(app=app, session_service=svc1)
            await svc1.create_session(app_name=app.name, user_id="dataops_lead", session_id="s1")
            ev1 = [
                ev
                async for ev in runner1.run_async(
                    user_id="dataops_lead",
                    session_id="s1",
                    new_message=types.Content(
                        role="user",
                        parts=[types.Part.from_text(text="Backfill 90 days of order_items.")],
                    ),
                    run_config=RunConfig(max_llm_calls=8),
                )
            ]
        finally:
            await _dispose(svc1)

        req_id = ""
        inv_id = ""
        for ev in ev1:
            for fc in ev.get_function_calls():
                if fc.name == "adk_request_input":
                    req_id = str(fc.id or INTERRUPT_ID)
                    inv_id = str(ev.invocation_id)
                    break
        assert req_id and inv_id, "Expected adk_request_input pause in Process 1."
        return await resume_durable_workflow(
            db_url, inv_id, req_id, decision, user_id="dataops_lead", session_id="s1"
        )


async def run_checks() -> None:
    """Assert both APPROVE and REJECT cross-process resumes persist exact state."""
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    rejected = await _run_cycle("REJECT")
    assert rejected["state"]["backfill_decision"] == "REJECT"
    assert rejected["state"]["ops_status"] == "blocked"
    assert "blocked" in rejected["final_text"].lower()
    assert "thelook_ops_classifier" not in rejected["authors"]

    approved = await _run_cycle("APPROVE")
    assert approved["state"]["backfill_decision"] == "APPROVE"
    assert approved["state"]["ops_status"] == "executed"
    assert "executed" in approved["final_text"].lower()
    assert "thelook_ops_classifier" not in approved["authors"]
    print("[offline] l01_2 solution checks passed (cross-process REJECT and APPROVE verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l01_2 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        asyncio.run(run_checks())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
