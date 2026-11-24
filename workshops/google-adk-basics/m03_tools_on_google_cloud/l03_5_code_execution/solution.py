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
"""Reference solution for Lesson l03_5: Exact Quantitative Analysis with BuiltInCodeExecutor."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.code_executors import BuiltInCodeExecutor
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent


def compute_thelook_unit_economics(
    orders: int,
    gross_revenue: float,
    return_rate_pct: float,
    cogs_ratio: float,
) -> dict[str, float]:
    """Compute exact AOV, net revenue after returns, and net gross profit rounded to 2 decimals."""
    if orders <= 0:
        raise ValueError(f"orders must be > 0, got {orders}.")
    if gross_revenue < 0.0:
        raise ValueError(f"gross_revenue must be >= 0, got {gross_revenue}.")
    if not 0.0 <= return_rate_pct <= 100.0:
        raise ValueError(f"return_rate_pct must be in [0, 100], got {return_rate_pct}.")
    if not 0.0 <= cogs_ratio <= 1.0:
        raise ValueError(f"cogs_ratio must be in [0, 1], got {cogs_ratio}.")

    aov = round(gross_revenue / orders, 2)
    net_revenue = round(gross_revenue * (1.0 - return_rate_pct / 100.0), 2)
    net_gross_profit = round(net_revenue * (1.0 - cogs_ratio), 2)
    return {
        "aov": aov,
        "net_revenue": net_revenue,
        "net_gross_profit": net_gross_profit,
    }


def build_code_execution_agent(model: str = "gemini-3.8-flash") -> LlmAgent:
    """Create a quantitative TheLook `LlmAgent` with `BuiltInCodeExecutor()` and `temperature=0.1`."""
    return LlmAgent(
        name="thelook_code_execution_analyst",
        model=model,
        description="Computes exact TheLook revenue, return-adjusted margin, and AOV using Python execution.",
        instruction=(
            "Write and execute Python code with BuiltInCodeExecutor for all arithmetic and "
            "margin calculations, reporting exact values to two decimal places."
        ),
        code_executor=BuiltInCodeExecutor(),
        generate_content_config=types.GenerateContentConfig(
            temperature=0.1,
            max_output_tokens=512,
        ),
    )


async def _run_offline_smoke(agent: LlmAgent) -> str:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        target = agent.model_copy(deep=True)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=target, app_name="l03_5_solution")
        await runner.session_service.create_session(
            app_name="l03_5_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text="Compute AOV, net revenue, and net gross profit for Outerwear & Coats."
                )
            ],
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
    metrics = compute_thelook_unit_economics(1420, 184250.0, 8.4, 0.42)
    assert metrics["aov"] == 129.75
    assert metrics["net_revenue"] == 168773.0
    assert metrics["net_gross_profit"] == 97888.34

    agent = build_code_execution_agent("gemini-3.8-flash")
    assert isinstance(agent.code_executor, BuiltInCodeExecutor)

    reply = asyncio.run(_run_offline_smoke(agent))
    for needle in ("129.75", "168,773.00", "97,888.34"):
        assert needle in reply, f"Expected {needle!r} in reply: {reply!r}"
    print("[offline] [OK] Lesson l03_5 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l03_5 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
