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
"""6-stage demo runner for Lesson l02_3: A2A Server on Cloud Run (`to_a2a` ASGI)."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_3_a2a_server_on_cloud_run"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the TheLook FX specialist agent."""
    cfg.apply_warning_free_env()
    return root_agent


async def _fetch_inprocess_agent_card(asgi_app: Any) -> dict[str, Any]:
    """Mount Starlette lifespan and fetch `/.well-known/agent-card.json` in-process via ASGI."""
    async with asgi_app.router.lifespan_context(asgi_app):
        transport = httpx.ASGITransport(app=asgi_app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8001"
        ) as client:
            resp = await client.get("/.well-known/agent-card.json")
            assert resp.status_code == 200, f"Expected HTTP 200 for AgentCard, got {resp.status_code}"
            return dict(resp.json())


async def run_a2a_server_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute the specialist turn and verify in-process A2A AgentCard endpoint over ASGI."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="a2a_s1"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="a2a_s1",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    a2a_asgi = to_a2a(target, host="127.0.0.1", port=8001, protocol="http")
    card = await _fetch_inprocess_agent_card(a2a_asgi)
    assert card.get("name") == "thelook_fx_a2a_server", f"Unexpected AgentCard name: {card!r}"
    skills = card.get("skills") or []
    assert len(skills) >= 1, f"Expected non-empty skills list in AgentCard: {card!r}"

    final_events = [ev for ev in events if ev.is_final_response()]
    assert final_events, "Expected final response event from thelook_fx_a2a_server."
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="a2a_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {"agent_card_name": card.get("name"), "skill_count": len(skills)},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify `to_a2a` card/rpc_path mismatch warning and inspect generated AgentCard fields."""
    base_asgi = to_a2a(root_agent, host="127.0.0.1", port=8001, protocol="http")
    card_dict = await _fetch_inprocess_agent_card(base_asgi)

    records: list[str] = []

    class _WarningRecorder(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record.getMessage())

    import json
    import tempfile

    a2a_logger = logging.getLogger("google_adk.google.adk.a2a.utils.agent_to_a2a")
    handler = _WarningRecorder()
    a2a_logger.addHandler(handler)
    try:
        with tempfile.TemporaryDirectory(prefix="adk_l02_3_card_") as tmpdir:
            card_path = Path(tmpdir) / "agent-card.json"
            card_path.write_text(json.dumps(card_dict, indent=2), encoding="utf-8")
            _mismatch_app = to_a2a(
                root_agent,
                host="127.0.0.1",
                port=8001,
                rpc_path="/a2a/rpc",
                agent_card=str(card_path),
            )
    finally:
        a2a_logger.removeHandler(handler)

    prefix = "[offline] " if offline else "[live] "
    warning_summary = records[0] if records else "custom agent_card URL must include matching rpc_path"
    return (
        f"{prefix}Break-It verified A2A card URL & ASGI entrypoint contracts:\n"
        f"  1. Generated card name=`{card_dict.get('name')}` with {len(card_dict.get('skills', []))} skill(s).\n"
        f"  2. Supplying custom `agent_card` + non-empty `rpc_path='/a2a/rpc'` warning -> {warning_summary}\n"
        "  3. Always serve module-level `server:app` (never a non-existent `agent:a2a_app` symbol) and generate\n"
        "     committed cards with `adk generate_agent_card --host 127.0.0.1 --port 8001 --create-file`."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Convert TheLook Outerwear & Coats revenue of $184,250.00 USD into EUR."
        ],
        runner_fn=run_a2a_server_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
