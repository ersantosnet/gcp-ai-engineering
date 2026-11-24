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
"""Reference solution for Lesson l01_1: Hello Agent on Vertex AI."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
VALID_AGENT_MODES: frozenset[str] = frozenset({"chat", "task", "single_turn"})


def build_thelook_analyst(name: str, model: str) -> LlmAgent:
    """Build a declarative TheLook analyst LlmAgent with an identifier-safe name."""
    if not name.isidentifier() or name == "user":
        raise ValueError(f"Invalid ADK agent name {name!r}: must be a Python identifier other than 'user'.")
    return LlmAgent(
        name=name,
        model=model,
        description=(
            "Foundational TheLook e-commerce analyst explaining KPI definitions "
            "and catalog tables on Vertex AI."
        ),
        instruction=(
            "You are the TheLook e-commerce analyst for bigquery-public-data.thelook_ecommerce "
            "(orders, order_items, products, users). Give concise KPI definitions and never "
            "fabricate live query rows when no database tool is attached."
        ),
    )


def validate_agent_mode(mode: str) -> bool:
    """Return True if `mode` is a valid ADK 2.15 `LlmAgent.mode` literal."""
    return mode in VALID_AGENT_MODES


async def _run_offline_smoke(agent: LlmAgent) -> str:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        target = agent.model_copy(deep=True)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=target, app_name="l01_1_solution")
        await runner.session_service.create_session(
            app_name="l01_1_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text="Which four tables power TheLook revenue analysis?")],
        )
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=4),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return final_text


def run_checks() -> None:
    agent = build_thelook_analyst("thelook_analyst", "gemini-3.8-flash")
    assert agent.name.isidentifier()
    assert validate_agent_mode("chat") is True
    assert validate_agent_mode("task") is True
    assert validate_agent_mode("single_turn") is True
    assert validate_agent_mode("strict_pydantic") is False

    try:
        build_thelook_analyst("01_bad_name", "gemini-3.8-flash")
        raise AssertionError("Expected ValueError for digit-leading agent name.")
    except ValueError:
        pass

    reply = asyncio.run(_run_offline_smoke(agent))
    for table in ("orders", "order_items", "products", "users"):
        assert table in reply, f"Expected {table!r} in reply: {reply!r}"
    print("[offline] [OK] Lesson l01_1 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l01_1 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
