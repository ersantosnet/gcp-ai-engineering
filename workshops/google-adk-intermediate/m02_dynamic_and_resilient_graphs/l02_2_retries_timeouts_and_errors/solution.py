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
"""Reference solution for Lesson l02_2: Selective RetryConfig filtering."""

from __future__ import annotations

import argparse
import asyncio
import sys

from adk_lab.config import AdkLabConfig
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import RetryConfig, Workflow, node
from google.genai import types


def build_selective_retry_workflow(error_type: str = "connection") -> tuple[Workflow, dict[str, int]]:
    """Build a Workflow retrying ConnectionError while failing fast on ValueError."""
    tracker = {"attempts": 0}

    @node(
        retry_config=RetryConfig(
            max_attempts=3,
            initial_delay=0.01,
            jitter=0.0,
            exceptions=[ConnectionError],
        ),
        timeout=0.5,
    )
    async def selective_node(node_input: str) -> Event:
        tracker["attempts"] += 1
        if tracker["attempts"] == 1:
            if error_type == "connection":
                raise ConnectionError("Transient network reset")
            raise ValueError("Permanent schema mismatch")
        msg = f"Recovered on attempt {tracker['attempts']}"
        return Event(
            content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
            output=msg,
            state={"attempts": tracker["attempts"]},
        )

    wf = Workflow(name=f"selective_retry_{error_type}", edges=[("START", selective_node)])
    return wf, tracker


async def _verify_async() -> None:
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    wf_conn, t_conn = build_selective_retry_workflow("connection")
    r1 = InMemoryRunner(agent=wf_conn, app_name="l02_2_sol_conn")
    await r1.session_service.create_session(app_name="l02_2_sol_conn", user_id="u", session_id="s1")
    async for _ in r1.run_async(
        user_id="u",
        session_id="s1",
        new_message=types.Content(role="user", parts=[types.Part.from_text(text="go")]),
    ):
        pass
    assert t_conn["attempts"] == 2, f"Expected ConnectionError to retry once, got {t_conn}"

    wf_val, t_val = build_selective_retry_workflow("value")
    r2 = InMemoryRunner(agent=wf_val, app_name="l02_2_sol_val")
    await r2.session_service.create_session(app_name="l02_2_sol_val", user_id="u", session_id="s2")
    caught_value_error = False
    try:
        async for _ in r2.run_async(
            user_id="u",
            session_id="s2",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text="go")]),
        ):
            pass
    except ValueError:
        caught_value_error = True
    assert caught_value_error, "Expected ValueError to propagate immediately without retry"
    assert t_val["attempts"] == 1, f"Expected 1 attempt on ValueError, got {t_val}"
    print("[PASS] l02_2 solution verified ConnectionError retried (2 attempts) and ValueError failed fast (1 attempt).")


def run_checks(offline: bool = True) -> None:
    asyncio.run(_verify_async())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Lesson l02_2 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
