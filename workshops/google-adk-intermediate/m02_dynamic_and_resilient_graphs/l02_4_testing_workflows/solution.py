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
"""Reference solution for Lesson l02_4: Parameterized branch & state-isolation test helpers."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent


def assert_workflow_route(events: Sequence[Any], expected_route: str) -> None:
    """Assert `expected_route` was emitted on `event.actions.route`."""
    observed = [
        ev.actions.route
        for ev in events
        if getattr(ev, "actions", None) is not None and ev.actions.route is not None
    ]
    assert expected_route in observed, f"Expected route {expected_route!r}; observed={observed}"


def assert_state_contract(state: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """Assert every `(key, value)` in `expected` matches `state`."""
    for key, want in expected.items():
        got = state.get(key)
        assert got == want, f"State mismatch for {key!r}: expected {want!r}, got {got!r}"


async def _verify_async(offline: bool) -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))

    with offline_mode_context(offline):
        if offline:
            patch_agent_models(root_agent, ScriptedLlm(script_data=script_data))
        runner = InMemoryRunner(agent=root_agent, app_name="l02_4_solution")
        cases = [
            ("sess_alert", "ALERT: Return spike in Jeans (+22%)", "alert"),
            ("sess_routine", "Routine daily summary: steady sales", "routine"),
        ]
        seen_raw_metrics: list[str] = []
        for sid, prompt, expected_route in cases:
            await runner.session_service.create_session(
                app_name="l02_4_solution", user_id="learner", session_id=sid
            )
            events = [
                ev
                async for ev in runner.run_async(
                    user_id="learner",
                    session_id=sid,
                    new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
                    run_config=RunConfig(max_llm_calls=6),
                )
            ]
            sess = await runner.session_service.get_session(
                app_name="l02_4_solution", user_id="learner", session_id=sid
            )
            state = dict(sess.state or {})
            assert_workflow_route(events, expected_route)
            assert_state_contract(
                state,
                {
                    "audit_logged": True,
                    "triage_route": expected_route,
                    "final_route": expected_route,
                    "raw_metric": prompt,
                },
            )
            seen_raw_metrics.append(state["raw_metric"])

        # Verify zero session state bleed between isolated sessions
        assert seen_raw_metrics[0] != seen_raw_metrics[1]
        print("[offline] [PASS] l02_4 solution verified parameterized alert & routine branch isolation.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async(offline=offline))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l02_4 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
