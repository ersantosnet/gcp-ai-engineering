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
"""Reference solution for Lesson l03_3: Agents as Tools (`AgentTool`)."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.events import collect_tool_calls
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import AgentTool
from google.genai import types

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def wrap_specialist_as_tool(specialist: LlmAgent) -> AgentTool:
    """Wrap `specialist` in a warning-free ADK 2.15 `AgentTool`."""
    return AgentTool(agent=specialist, include_plugins=False)


async def _run_offline_hierarchy_check() -> tuple[list[str], int, str]:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    inner_calls = 0

    with offline_mode_context(True):
        bq = FakeBigQueryClient(project="my-project-id")

        def fetch_category_metrics(category: str) -> dict[str, Any]:
            nonlocal inner_calls
            inner_calls += 1
            rows = bq.query(
                "SELECT category, orders, revenue_usd FROM order_items JOIN products LIMIT 5",
                maximum_bytes_billed=50 * 1024 * 1024,
            )
            matched = [r for r in rows if str(r.get("category", "")).lower() == category.strip().lower()]
            return {"category": category, "rows": matched or rows[:1]}

        specialist = lesson_agent.sql_specialist.model_copy(
            update={"tools": [fetch_category_metrics]}
        )
        coordinator = lesson_agent.root_agent.model_copy(
            update={"tools": [wrap_specialist_as_tool(specialist)]}
        )
        patch_agent_models(coordinator, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=coordinator, app_name="l03_3_solution")
        await runner.session_service.create_session(
            app_name="l03_3_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text="Executive briefing on Outerwear & Coats.")],
        )
        events = []
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=8),
        ):
            events.append(event)
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return [c["name"] for c in collect_tool_calls(events)], inner_calls, final_text


def run_checks() -> None:
    tool = wrap_specialist_as_tool(lesson_agent.sql_specialist)
    assert tool.name == "thelook_sql_specialist"
    assert tool.include_plugins is False

    outer_called, inner_count, reply = asyncio.run(_run_offline_hierarchy_check())
    assert "thelook_sql_specialist" in outer_called, f"Expected AgentTool call, got {outer_called}"
    assert inner_count == 1, f"Expected inner fetch_category_metrics to execute once, got {inner_count}"
    assert "Outerwear & Coats" in reply and "184,250" in reply
    print("[offline] [OK] Lesson l03_3 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l03_3 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
