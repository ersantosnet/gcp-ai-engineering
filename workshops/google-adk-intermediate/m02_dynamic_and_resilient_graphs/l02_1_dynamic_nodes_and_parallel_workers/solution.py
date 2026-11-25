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
"""Reference solution for Lesson l02_1: 3-worker bounded dynamic fan-out over 6 items."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from adk_lab.config import AdkLabConfig
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow, node
from google.genai import types

SIX_ITEMS = [
    "Outerwear & Coats",
    "Jeans",
    "Sweaters",
    "Accessories",
    "Active",
    "Dresses",
]


def build_six_item_worker_workflow() -> Workflow:
    """Build a dynamic Workflow fanning out 6 categories with max_parallel_workers=3."""
    meter = {"active": 0, "peak": 0}

    @node(parallel_worker=True, max_parallel_workers=3)
    async def process_item_worker(node_input: str) -> dict[str, Any]:
        meter["active"] += 1
        meter["peak"] = max(meter["peak"], meter["active"])
        await asyncio.sleep(0.02)
        meter["active"] -= 1
        return {"item": node_input, "status": "ok"}

    @node(rerun_on_resume=True)
    async def dispatch_six_items(node_input: str, ctx: Context) -> Event:
        results = await ctx.run_node(process_item_worker, node_input=list(SIX_ITEMS))
        ordered = [r["item"] for r in results]
        summary = f"Processed {len(ordered)} items with peak={meter['peak']}"
        return Event(
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
            output=summary,
            state={"ordered_items": ordered, "peak_workers": meter["peak"]},
        )

    return Workflow(
        name="six_item_bounded_worker_solution",
        edges=[("START", dispatch_six_items)],
    )


async def _verify_async() -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    wf = build_six_item_worker_workflow()
    runner = InMemoryRunner(agent=wf, app_name="l02_1_solution")
    await runner.session_service.create_session(
        app_name="l02_1_solution", user_id="learner", session_id="s1"
    )
    async for _ in runner.run_async(
        user_id="learner",
        session_id="s1",
        new_message=types.Content(role="user", parts=[types.Part.from_text(text="run 6 items")]),
    ):
        pass
    session = await runner.session_service.get_session(
        app_name="l02_1_solution", user_id="learner", session_id="s1"
    )
    state = dict(session.state or {})
    assert state["ordered_items"] == SIX_ITEMS, f"Order mismatch: {state}"
    assert 1 <= state["peak_workers"] <= 3, f"Peak exceeded cap 3: {state}"
    print(f"[PASS] l02_1 solution verified 6-item order preservation (peak={state['peak_workers']}/3).")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l02_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
