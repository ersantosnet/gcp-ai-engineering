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
"""Reference solution for Lesson l01_4: 3-way RoutingMap with DEFAULT_ROUTE."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import DEFAULT_ROUTE, Workflow
from google.genai import types


def route_return_rate(node_input: str) -> Event:
    """Classify TheLook return-rate alerts into critical, warning, or unmapped info."""
    lowered = str(node_input).lower()
    tier = "critical" if "critical" in lowered else ("warning" if "warning" in lowered else "info")
    return Event(output=f"tier={tier}", route=tier, state={"return_tier": tier})


def handle_critical(node_input: str) -> Event:
    text = f"CRITICAL handler: {node_input}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
        output=text,
        state={"handler": "critical"},
    )


def handle_warning(node_input: str) -> Event:
    text = f"WARNING handler: {node_input}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
        output=text,
        state={"handler": "warning"},
    )


def handle_default(node_input: str) -> Event:
    text = f"DEFAULT handler: {node_input}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
        output=text,
        state={"handler": "default"},
    )


def build_return_routing_workflow() -> Workflow:
    """Build a deterministic 3-way RoutingMap Workflow with DEFAULT_ROUTE fallback."""
    return Workflow(
        name="return_rate_routing_solution",
        edges=[
            ("START", route_return_rate),
            (
                route_return_rate,
                {
                    "critical": handle_critical,
                    "warning": handle_warning,
                    DEFAULT_ROUTE: handle_default,
                },
            ),
        ],
    )


async def _verify_async() -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()
    wf = build_return_routing_workflow()
    runner = InMemoryRunner(agent=wf, app_name="l01_4_solution")

    for sid, prompt, want_route, want_handler in [
        ("s_warn", "WARNING: Jeans return rate reached 18%", "warning", "warning"),
        ("s_info", "INFO: Daily return rate steady at 6%", "info", "default"),
    ]:
        await runner.session_service.create_session(
            app_name="l01_4_solution", user_id="learner", session_id=sid
        )
        events = [
            ev
            async for ev in runner.run_async(
                user_id="learner",
                session_id=sid,
                new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
            )
        ]
        routes = [
            ev.actions.route
            for ev in events
            if getattr(ev, "actions", None) is not None and ev.actions.route is not None
        ]
        session = await runner.session_service.get_session(
            app_name="l01_4_solution", user_id="learner", session_id=sid
        )
        state = dict(session.state or {})
        assert routes == [want_route], f"Expected {want_route}, got {routes}"
        assert state["handler"] == want_handler, f"Expected handler {want_handler}, got {state}"
    print("[PASS] l01_4 solution verified explicit warning route and unmapped DEFAULT_ROUTE fallback.")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l01_4 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
