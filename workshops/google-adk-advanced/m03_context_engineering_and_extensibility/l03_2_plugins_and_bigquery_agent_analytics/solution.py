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
"""Reference solution for Lesson l03_2: Custom LatencyBudgetPlugin on App(plugins=[...])."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from google.adk.agents import LlmAgent, RunConfig
from google.adk.apps import App
from google.adk.plugins import BasePlugin
from google.adk.runners import InMemoryRunner
from google.adk.tools import BaseTool, ToolContext
from google.genai import types


class LatencyBudgetPlugin(BasePlugin):
    """Record per-tool latency in milliseconds and flag tools exceeding `threshold_ms`."""

    def __init__(self, threshold_ms: float = 5.0, name: str = "latency_budget_plugin") -> None:
        super().__init__(name=name)
        self.threshold_ms = float(threshold_ms)
        self._starts: dict[str, float] = {}
        self.durations_ms: list[tuple[str, float]] = []
        self.slow_tools: list[str] = []

    async def before_tool_callback(
        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext
    ) -> dict[str, Any] | None:
        key = tool_context.function_call_id or tool.name
        self._starts[key] = time.perf_counter()
        return None

    async def after_tool_callback(
        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext, result: dict[str, Any]
    ) -> dict[str, Any] | None:
        key = tool_context.function_call_id or tool.name
        started = self._starts.pop(key, time.perf_counter())
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        self.durations_ms.append((tool.name, round(elapsed_ms, 3)))
        if elapsed_ms > self.threshold_ms:
            self.slow_tools.append(tool.name)
        return None


async def run_checks() -> None:
    """Assert plugin execution inside `App(plugins=[...])` records latency and flags slow tools."""
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    def slow_kpi_lookup(category: str) -> dict[str, Any]:
        time.sleep(0.015)
        return {"category": category, "gross_margin_pct": 46.8}

    plugin = LatencyBudgetPlugin(threshold_ms=5.0)
    agent = LlmAgent(
        name="sol_latency_agent",
        model=cfg.gemini_model,
        instruction="Call slow_kpi_lookup for Outerwear & Coats.",
        tools=[slow_kpi_lookup],
    )
    app = App(name="sol_l03_2_app", root_agent=agent, plugins=[plugin])
    patch_agent_models(
        app,
        ScriptedLlm(
            script_data={
                "turns": [
                    {
                        "function_call": {
                            "name": "slow_kpi_lookup",
                            "args": {"category": "Outerwear & Coats"},
                        }
                    },
                    {"text": "[offline] Latency budget checked."},
                ]
            }
        ),
    )
    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(app_name=app.name, user_id="u1", session_id="s1")
    async for _ev in runner.run_async(
        user_id="u1",
        session_id="s1",
        new_message=types.Content(role="user", parts=[types.Part.from_text(text="Run lookup.")]),
        run_config=RunConfig(max_llm_calls=6),
    ):
        pass
    assert len(plugin.durations_ms) == 1
    assert plugin.slow_tools == ["slow_kpi_lookup"], f"Expected slow tool flagged, got {plugin.slow_tools}"
    print(f"[offline] l03_2 solution checks passed (durations_ms={plugin.durations_ms}, slow={plugin.slow_tools}).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l03_2 solution.")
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
