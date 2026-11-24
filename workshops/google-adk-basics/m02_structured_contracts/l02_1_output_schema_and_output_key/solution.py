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
"""Reference solution for Lesson l02_1: Output Schema, Output Key, and Tools."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.events import collect_tool_calls
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def classify_kpi_row(raw: dict[str, object]) -> lesson_agent.TheLookCategoryKpiRow:
    """Compute `risk_flag` and validate `raw` against `TheLookCategoryKpiRow`."""
    payload = dict(raw)
    return_rate = float(payload["return_rate_pct"])  # type: ignore[arg-type]
    payload["risk_flag"] = "WATCH_RETURNS" if return_rate >= 10.0 else "HEALTHY"
    return lesson_agent.TheLookCategoryKpiRow.model_validate(payload)


async def _run_offline_contract_check() -> tuple[dict[str, object], list[str]]:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        target = lesson_agent.root_agent.model_copy(deep=True)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=target, app_name="l02_1_solution")
        await runner.session_service.create_session(
            app_name="l02_1_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text="Produce the BigQuery KPI row for Outerwear & Coats.")],
        )
        events = []
        saw_final = False
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=6),
        ):
            events.append(event)
            if event.is_final_response():
                saw_final = True
        assert saw_final, "Expected at least one final response event."
        fresh_session = await runner.session_service.get_session(
            app_name="l02_1_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        assert fresh_session is not None
        called = [c["name"] for c in collect_tool_calls(events)]
        return dict(fresh_session.state), called


def run_checks() -> None:
    healthy = classify_kpi_row(
        {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4}
    )
    watch = classify_kpi_row(
        {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 11.2}
    )
    assert healthy.risk_flag == "HEALTHY"
    assert watch.risk_flag == "WATCH_RETURNS"

    try:
        classify_kpi_row(
            {"category": "Jeans", "orders": -1, "revenue_usd": 100.0, "return_rate_pct": 5.0}
        )
        raise AssertionError("Expected ValidationError for negative order count.")
    except ValidationError:
        pass

    state, called_tools = asyncio.run(_run_offline_contract_check())
    assert "get_thelook_category_snapshot" in called_tools, f"Tool not called: {called_tools}"
    saved = lesson_agent.TheLookCategoryKpiRow.model_validate(state["thelook_kpi_row"])
    assert saved.category == "Outerwear & Coats"
    assert saved.risk_flag == "HEALTHY"
    print("[offline] [OK] Lesson l02_1 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l02_1 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
