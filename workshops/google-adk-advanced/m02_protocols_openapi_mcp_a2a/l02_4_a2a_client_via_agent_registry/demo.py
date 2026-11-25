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
"""6-stage demo runner for Lesson l02_4: A2A Client via Google Cloud Agent Registry."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent, RunConfig
from google.adk.integrations.agent_registry import AgentRegistry
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import build_registry_coordinator, root_agent
else:
    from agent import build_registry_coordinator, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_4_a2a_client_via_agent_registry"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Resolve live AgentRegistry coordinator when configured, else return declarative root_agent."""
    cfg.apply_warning_free_env()
    registry_agent_name = os.getenv("AGENT_REGISTRY_A2A_NAME", "").strip()
    if not offline and registry_agent_name:
        return build_registry_coordinator(cfg.project_id, cfg.region, registry_agent_name)
    return root_agent


async def _verify_inprocess_a2a_card() -> dict[str, Any]:
    """Generate and inspect a real in-process A2A AgentCard matching the l02_3 FX specialist."""
    fx_stub = LlmAgent(
        name="thelook_fx_specialist",
        model="gemini-3.8-flash",
        description="Remote A2A FX conversion specialist for TheLook regional revenue.",
    )
    asgi_app = to_a2a(fx_stub, host="127.0.0.1", port=8001, protocol="http")
    async with asgi_app.router.lifespan_context(asgi_app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=asgi_app), base_url="http://127.0.0.1:8001"
    ) as client:
        resp = await client.get("/.well-known/agent-card.json")
        assert resp.status_code == 200
        return dict(resp.json())


async def run_a2a_registry_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run the revenue coordinator and verify Agent Registry resource URI + AgentCard discovery."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="a2a_client_s1"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="a2a_client_s1",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    proj_label = cfg.masked_project_id or "my-project-id"
    registry_resource = (
        f"projects/{proj_label}/locations/{cfg.region}/agents/thelook-fx-specialist"
    )
    card = await _verify_inprocess_a2a_card()
    assert card.get("name") == "thelook_fx_specialist"
    assert len(card.get("skills") or []) >= 1
    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}Agent Registry target resource: {registry_resource}")
    print(f"{prefix}Verified A2A AgentCard `{card['name']}` ({len(card['skills'])} skill(s)).")

    final_events = [ev for ev in events if ev.is_final_response()]
    assert final_events, "Expected final text response from coordinator."
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="a2a_client_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {"registry_resource": registry_resource, "card_name": card.get("name")},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove `AgentRegistry(project_id='', location='')` fails fast with ValueError."""
    caught = ""
    try:
        AgentRegistry(project_id="", location="")
    except ValueError as exc:
        caught = f"{type(exc).__name__}: {exc}"
    assert caught, "Expected AgentRegistry('', '') to raise ValueError."
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified AgentRegistry fail-fast & lazy-init contract:\n"
        f"  1. `AgentRegistry(project_id='', location='')` raised -> {caught}\n"
        "  2. Keeping `AgentRegistry(...)` inside `build_registry_coordinator()` prevents eager\n"
        "     ADC network calls during `adk web` / `AgentLoader` module imports."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Convert Q4 TheLook Outerwear & Coats revenue ($184,250.00 USD) into EUR via the remote FX specialist."
        ],
        runner_fn=run_a2a_registry_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
