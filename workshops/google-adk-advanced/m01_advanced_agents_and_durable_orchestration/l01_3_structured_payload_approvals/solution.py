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
"""Reference solution for Lesson l01_3: Structured Approval Payload Validation."""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from collections.abc import Mapping
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import ToolContext
from google.genai import types

ALLOWED_COST_CENTERS: frozenset[str] = frozenset({"FIN-09", "MKT-02", "OPS-04"})
APPROVAL_CODE_RE = re.compile(r"^TL-\d{4}$")


def validate_approval_payload(payload: Mapping[str, Any]) -> tuple[bool, str]:
    """Validate `approval_code` (`^TL-\\d{4}$`) and `cost_center` allowlist."""
    if not isinstance(payload, Mapping):
        return False, "payload_must_be_mapping"
    code = str(payload.get("approval_code", "")).strip()
    center = str(payload.get("cost_center", "")).strip().upper()
    if not APPROVAL_CODE_RE.match(code):
        return False, f"invalid_approval_code:{code}"
    if center not in ALLOWED_COST_CENTERS:
        return False, f"disallowed_cost_center:{center}"
    return True, "approved"


async def _run_two_turn_resume(payload: dict[str, str]) -> dict[str, Any]:
    def guarded_export(row_limit: int, tool_context: ToolContext) -> dict[str, Any]:
        conf = tool_context.tool_confirmation
        if conf is None:
            tool_context.request_confirmation(
                hint="Provide approval_code and cost_center.",
                payload={"approval_code": "", "cost_center": ""},
            )
            return {"status": "PENDING_CONFIRMATION"}
        ok, reason = validate_approval_payload(conf.payload if isinstance(conf.payload, dict) else {})
        status = "EXPORTED" if (conf.confirmed and ok) else "REJECTED"
        tool_context.state["export_status"] = status
        tool_context.state["validation_reason"] = reason
        return {"status": status, "reason": reason, "row_limit": row_limit}

    cfg = AdkLabConfig.from_env()
    agent = LlmAgent(
        name="sol_payload_approver",
        model=cfg.gemini_model,
        instruction="Call guarded_export with row_limit=25000.",
        tools=[guarded_export],
    )
    app = App(
        name="sol_l01_3_app",
        root_agent=agent,
        resumability_config=ResumabilityConfig(is_resumable=True),
    )
    patch_agent_models(
        app,
        ScriptedLlm(
            script_data={
                "turns": [
                    {"function_call": {"name": "guarded_export", "args": {"row_limit": 25000}}},
                    {"text": "[offline] Resume turn completed."},
                ]
            }
        ),
    )
    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(app_name=app.name, user_id="u1", session_id="s1")
    ev1 = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="Export 25000 rows.")]),
            run_config=RunConfig(max_llm_calls=6),
        )
    ]
    cid = ""
    inv = ""
    for ev in ev1:
        for fc in ev.get_function_calls():
            if fc.name == "adk_request_confirmation":
                cid = str(fc.id)
                inv = str(ev.invocation_id)
                break
    assert cid and inv
    async for _ev in runner.run_async(
        user_id="u1",
        session_id="s1",
        invocation_id=inv,
        new_message=types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=cid,
                        name="adk_request_confirmation",
                        response={"confirmed": True, "payload": payload},
                    )
                )
            ],
        ),
        run_config=RunConfig(max_llm_calls=6),
    ):
        pass
    sess = await runner.session_service.get_session(app_name=app.name, user_id="u1", session_id="s1")
    return dict(getattr(sess, "state", None) or {})


async def run_checks() -> None:
    """Assert valid and tampered approval payloads across full 2-turn InMemoryRunner cycles."""
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    assert validate_approval_payload({"approval_code": "TL-4821", "cost_center": "FIN-09"}) == (True, "approved")
    assert validate_approval_payload({"approval_code": "BAD-0000", "cost_center": "FIN-09"})[0] is False
    assert validate_approval_payload({"approval_code": "TL-4821", "cost_center": "UNKNOWN"})[0] is False

    ok_state = await _run_two_turn_resume({"approval_code": "TL-4821", "cost_center": "MKT-02"})
    assert ok_state["export_status"] == "EXPORTED"
    bad_state = await _run_two_turn_resume({"approval_code": "TL-99", "cost_center": "FIN-09"})
    assert bad_state["export_status"] == "REJECTED"
    print("[offline] l01_3 solution checks passed (valid & tampered 2-turn payload resume verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l01_3 solution.")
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
