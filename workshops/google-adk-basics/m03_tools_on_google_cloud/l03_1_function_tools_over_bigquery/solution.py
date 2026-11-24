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
"""Reference solution for Lesson l03_1: Typed Function Tools over BigQuery."""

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
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
MIN_BYTES_BILLED = 10_485_760


def validate_query_guardrails(limit: int, max_bytes_billed: int) -> dict[str, Any]:
    """Validate `limit` (1..20) and `max_bytes_billed` (>= 10_485_760) for a BigQuery tool."""
    if not 1 <= limit <= 20:
        return {"status": "error", "error": "limit must be between 1 and 20."}
    if max_bytes_billed < MIN_BYTES_BILLED:
        return {"status": "error", "error": f"max_bytes_billed must be >= {MIN_BYTES_BILLED}."}
    return {"status": "ok", "limit": limit, "max_bytes_billed": max_bytes_billed}


def build_thelook_function_agent(tool_fn: Any) -> LlmAgent:
    """Create an `LlmAgent` exposing `tool_fn` for TheLook BigQuery revenue lookups."""
    return LlmAgent(
        name="thelook_bigquery_function_agent",
        model="gemini-3.8-flash",
        description="TheLook analyst equipped with a byte-capped BigQuery Python function tool.",
        instruction=(
            "Call `query_thelook_category_revenue` to fetch top TheLook categories and "
            "summarize the returned revenue figures accurately."
        ),
        tools=[tool_fn],
    )


async def _run_offline_tool_check() -> tuple[list[str], str]:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        bq = FakeBigQueryClient(project="my-project-id")

        def query_thelook_category_revenue(
            limit: int = 5,
            max_bytes_billed: int = 50 * 1024 * 1024,
        ) -> dict[str, Any]:
            guard = validate_query_guardrails(limit, max_bytes_billed)
            if guard["status"] != "ok":
                return guard
            rows = bq.query(
                "SELECT category, orders, revenue_usd FROM order_items JOIN products LIMIT 5",
                maximum_bytes_billed=max_bytes_billed,
            )
            return {"status": "ok", "rows": rows[:limit]}

        target = build_thelook_function_agent(query_thelook_category_revenue)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=target, app_name="l03_1_solution")
        await runner.session_service.create_session(
            app_name="l03_1_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text="What are the top 3 categories by completed revenue?")],
        )
        events = []
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=6),
        ):
            events.append(event)
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return [c["name"] for c in collect_tool_calls(events)], final_text


def run_checks() -> None:
    assert validate_query_guardrails(3, 50 * 1024 * 1024)["status"] == "ok"
    assert validate_query_guardrails(0, 50 * 1024 * 1024)["status"] == "error"
    assert validate_query_guardrails(25, 50 * 1024 * 1024)["status"] == "error"
    assert validate_query_guardrails(5, 1_000)["status"] == "error"

    called, reply = asyncio.run(_run_offline_tool_check())
    assert "query_thelook_category_revenue" in called, f"Expected tool call, got {called}"
    assert "Outerwear & Coats" in reply and "184,250" in reply
    print("[offline] [OK] Lesson l03_1 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l03_1 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
