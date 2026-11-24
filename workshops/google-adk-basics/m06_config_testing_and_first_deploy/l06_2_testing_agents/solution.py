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
"""Lesson l06_2 Reference Solution — Deterministic In-Memory Agent Contract Testing."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence
from typing import Any

from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.events import collect_tool_calls, extract_final_text
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent


def run_in_memory_contract_test(revenue_usd: float, cost_usd: float) -> dict[str, Any]:
    """Execute `thelook_testable_analyst` offline and assert tool call + state delta."""
    expected_pct = round(((revenue_usd - cost_usd) / revenue_usd) * 100.0, 2)

    async def _run() -> dict[str, Any]:
        clone = lesson_agent.root_agent.model_copy(deep=True)
        script = {
            "turns": [
                {
                    "function_call": {
                        "name": "calculate_gross_margin",
                        "args": {"revenue_usd": revenue_usd, "cost_usd": cost_usd},
                    }
                },
                {"text": f"[offline] Gross margin computed as {expected_pct}%."},
            ]
        }
        with offline_mode_context(True):
            patch_agent_models(clone, ScriptedLlm(script_data=script))
            runner = InMemoryRunner(agent=clone, app_name="l06_2_solution")
            await runner.session_service.create_session(
                app_name="l06_2_solution",
                user_id="tester",
                session_id="contract_01",
            )
            msg = types.Content(
                role="user",
                parts=[types.Part.from_text(text=f"Margin for {revenue_usd} revenue and {cost_usd} cost.")],
            )
            events: list[Any] = []
            async for ev in runner.run_async(
                user_id="tester",
                session_id="contract_01",
                new_message=msg,
            ):
                _ = ev.is_final_response()
                events.append(ev)

            fresh = await runner.session_service.get_session(
                app_name="l06_2_solution",
                user_id="tester",
                session_id="contract_01",
            )
            assert fresh is not None
            return {
                "tools_called": [c["name"] for c in collect_tool_calls(events)],
                "last_margin_pct": fresh.state.get("last_margin_pct"),
                "final_text": extract_final_text(events),
            }

    return asyncio.run(_run())


def run_checks() -> None:
    """Verify tool call contract and `last_margin_pct` state mutation."""
    res = run_in_memory_contract_test(184250.0, 105022.5)
    assert "calculate_gross_margin" in res["tools_called"]
    assert res["last_margin_pct"] == 43.0
    assert "43.0%" in res["final_text"]
    print("[offline] l06_2 solution checks passed:", res)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_2 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
