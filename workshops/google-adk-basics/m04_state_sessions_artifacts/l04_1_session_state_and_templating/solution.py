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
"""Lesson l04_1 Reference Solution — Scoped State Persistence and Optional `{key?}` Templating."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models


def update_kpi_watchlist(metric: str, tool_context: ToolContext) -> dict[str, str]:
    """Store `metric` across session, user:, app:, and temp: state scopes."""
    tool_context.state["active_metric"] = metric
    tool_context.state["user:watchlist_metric"] = metric
    tool_context.state["app:kpi_catalog"] = "thelook_ecommerce"
    tool_context.state["temp:last_metric_check"] = metric
    return {"status": "saved", "metric": metric}


def verify_cross_session_persistence() -> dict[str, Any]:
    """Run an offline LlmAgent across two sessions to verify all four state scopes."""

    async def _run() -> dict[str, Any]:
        agent = LlmAgent(
            name="thelook_watchlist_analyst",
            model="gemini-3.8-flash",
            description="Tracks TheLook KPI watchlists across session scopes.",
            instruction="Analyst: {user_name?}. Active metric: {active_metric?}. Call update_kpi_watchlist.",
            tools=[update_kpi_watchlist],
        )
        script = {
            "turns": [
                {"function_call": {"name": "update_kpi_watchlist", "args": {"metric": "gross_margin_pct"}}},
                {"text": "[offline] Saved gross_margin_pct to session and user: watchlist scopes."},
            ]
        }
        with offline_mode_context(True):
            patch_agent_models(agent, ScriptedLlm(script_data=script))
            svc = InMemorySessionService()
            runner = Runner(app_name="l04_1_solution", agent=agent, session_service=svc)

            await svc.create_session(app_name="l04_1_solution", user_id="u1", session_id="s1")
            final_texts: list[str] = []
            msg = types.Content(role="user", parts=[types.Part.from_text(text="Watch gross_margin_pct.")])
            async for event in runner.run_async(user_id="u1", session_id="s1", new_message=msg):
                if event.is_final_response() and event.content and event.content.parts:
                    final_texts.extend(p.text for p in event.content.parts if p.text)

            s1_fresh = await svc.get_session(app_name="l04_1_solution", user_id="u1", session_id="s1")
            assert s1_fresh is not None
            s2 = await svc.create_session(app_name="l04_1_solution", user_id="u1", session_id="s2")
            return {
                "final_text": "\n".join(final_texts),
                "session_1_state": dict(s1_fresh.state),
                "session_2_state": dict(s2.state),
                "user_scope_persisted": s2.state.get("user:watchlist_metric") == "gross_margin_pct",
                "app_scope_persisted": s2.state.get("app:kpi_catalog") == "thelook_ecommerce",
                "temp_scope_discarded": "temp:last_metric_check" not in s1_fresh.state,
                "session_scope_isolated": "active_metric" not in s2.state,
            }

    return asyncio.run(_run())


def run_checks() -> None:
    """Verify cross-session user:/app: persistence, temp: eviction, and `{key?}` safety."""
    result = verify_cross_session_persistence()
    assert result["user_scope_persisted"] is True
    assert result["app_scope_persisted"] is True
    assert result["temp_scope_discarded"] is True
    assert result["session_scope_isolated"] is True
    assert "gross_margin_pct" in result["final_text"]
    print("[offline] l04_1 solution checks passed:", result["session_2_state"])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
