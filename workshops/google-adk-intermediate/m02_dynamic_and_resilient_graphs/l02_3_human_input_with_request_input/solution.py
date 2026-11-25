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
"""Reference solution for Lesson l02_3: Resumable RequestInput with 500 MB ceiling guard."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from adk_lab.config import AdkLabConfig
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event, RequestInput
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow, node
from google.genai import types

if __package__:
    from .agent import (
        INTERRUPT_ID,
        BackfillApproval,
        abort_rejected_backfill,
        execute_approved_backfill,
    )
else:
    from agent import (
        INTERRUPT_ID,
        BackfillApproval,
        abort_rejected_backfill,
        execute_approved_backfill,
    )


def build_capped_approval_app(max_allowed_mb: int = 500) -> App:
    """Build a resumable App that rejects any approval exceeding `max_allowed_mb`."""

    @node(rerun_on_resume=True)
    def capped_budget_gate(node_input: str, ctx: Context) -> Event | RequestInput:
        if INTERRUPT_ID not in ctx.resume_inputs:
            return RequestInput(
                interrupt_id=INTERRUPT_ID,
                message=f"Approve backfill scan (hard policy ceiling {max_allowed_mb} MB)?",
                payload={"max_allowed_mb": max_allowed_mb},
                response_schema=BackfillApproval,
            )
        ans = ctx.resume_inputs[INTERRUPT_ID]
        is_dict = isinstance(ans, dict)
        approved = bool(ans["approved"] if is_dict else ans.approved)
        max_mb = int(ans.get("max_mb", 0) if is_dict else ans.max_mb)
        note = str(ans.get("reviewer_note", "") if is_dict else ans.reviewer_note)
        within_cap = approved and max_mb <= max_allowed_mb
        final_note = note if within_cap else f"Exceeded policy ceiling ({max_mb} MB > {max_allowed_mb} MB)"
        return Event(
            output={"approved": within_cap, "max_mb": max_mb, "note": final_note},
            route="approved" if within_cap else "rejected",
            state={"within_policy_cap": within_cap, "requested_max_mb": max_mb},
        )

    wf = Workflow(
        name="capped_request_input_solution",
        edges=[
            ("START", capped_budget_gate),
            (
                capped_budget_gate,
                {"approved": execute_approved_backfill, "rejected": abort_rejected_backfill},
            ),
        ],
    )
    return App(
        name="l02_3_capped_solution",
        root_agent=wf,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )


async def _drain_case(target_app: App, session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    runner = InMemoryRunner(app=target_app)
    await runner.session_service.create_session(
        app_name=target_app.name, user_id="learner", session_id=session_id
    )
    t1 = [
        ev
        async for ev in runner.run_async(
            user_id="learner",
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="backfill")]),
        )
    ]
    inv_id = t1[-1].invocation_id
    t2 = [
        ev
        async for ev in runner.run_async(
            user_id="learner",
            session_id=session_id,
            invocation_id=inv_id,
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=INTERRUPT_ID, name="adk_request_input", response=payload
                        )
                    )
                ],
            ),
        )
    ]
    routes = [
        ev.actions.route
        for ev in t2
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    sess = await runner.session_service.get_session(
        app_name=target_app.name, user_id="learner", session_id=session_id
    )
    return {"routes": routes, "state": dict(sess.state or {})}


async def _verify_async() -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    target_app = build_capped_approval_app(max_allowed_mb=500)

    ok_res = await _drain_case(
        target_app, "s_ok", {"approved": True, "max_mb": 150, "reviewer_note": "Within cap"}
    )
    assert ok_res["routes"] == ["approved"]
    assert ok_res["state"]["backfill_status"] == "executed"

    cap_res = await _drain_case(
        target_app, "s_over", {"approved": True, "max_mb": 900, "reviewer_note": "Too large"}
    )
    assert cap_res["routes"] == ["rejected"]
    assert cap_res["state"]["backfill_status"] == "cancelled"
    print("[PASS] l02_3 solution verified RequestInput resume for 150 MB (approved) and 900 MB (rejected).")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l02_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
