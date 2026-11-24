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
"""Lesson l04_3 Reference Solution — FirestoreSessionService & DatabaseSessionService(db_url=...)."""

from __future__ import annotations

import argparse
import asyncio
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.integrations.firestore import FirestoreSessionService
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.cloud import firestore
from google.genai import types

from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models


def build_session_service(
    backend: str,
    *,
    project_id: str = "my-project-id",
    database_id: str = "adk-basics-sessions",
    db_url: str | None = None,
) -> Any:
    """Construct a persistent ADK 2.15 session service for `firestore` or `database`."""
    choice = backend.strip().lower()
    if choice == "firestore":
        client = firestore.AsyncClient(project=project_id, database=database_id)
        return FirestoreSessionService(client=client)
    if choice == "database":
        if not db_url or not db_url.strip():
            raise ValueError("db_url is required when backend='database'.")
        return DatabaseSessionService(db_url=db_url.strip())
    raise ValueError(f"Unsupported backend {backend!r}; expected 'firestore' or 'database'.")


def verify_sqlite_cold_restart() -> dict[str, Any]:
    """Persist Turn 1 in a temp SQLite database, close, reopen fresh, and verify Turn 2 recall."""

    async def _run() -> dict[str, Any]:
        agent = LlmAgent(
            name="thelook_persistent_solution",
            model="gemini-3.8-flash",
            description="Persistent session solution agent.",
            instruction="Remember the user's TheLook category across restarts.",
        )
        script = {
            "turns": [
                {"text": "[offline] Stored your Q4 Outerwear & Coats ownership."},
                {"text": "[offline] Reloaded session confirms you own Outerwear & Coats for Q4."},
            ]
        }
        with offline_mode_context(True), tempfile.TemporaryDirectory(prefix="adk_l04_3_sol_") as tmp_dir:
            patch_agent_models(agent, ScriptedLlm(script_data=script))
            db_url = f"sqlite+aiosqlite:///{Path(tmp_dir) / 'sessions.db'}"

            svc_1 = build_session_service("database", db_url=db_url)
            try:
                runner_1 = Runner(app_name="l04_3_sol", agent=agent, session_service=svc_1)
                await svc_1.create_session(app_name="l04_3_sol", user_id="u1", session_id="s1")
                msg_1 = types.Content(role="user", parts=[types.Part.from_text(text="I own Outerwear & Coats.")])
                async for ev in runner_1.run_async(user_id="u1", session_id="s1", new_message=msg_1):
                    _ = ev.is_final_response()
            finally:
                await svc_1.close()

            svc_2 = build_session_service("database", db_url=db_url)
            try:
                reloaded = await svc_2.get_session(app_name="l04_3_sol", user_id="u1", session_id="s1")
                assert reloaded is not None
                reloaded_count = len(reloaded.events)
                runner_2 = Runner(app_name="l04_3_sol", agent=agent, session_service=svc_2)
                msg_2 = types.Content(role="user", parts=[types.Part.from_text(text="What do I own?")])
                finals: list[str] = []
                async for ev in runner_2.run_async(user_id="u1", session_id="s1", new_message=msg_2):
                    if ev.is_final_response() and ev.content and ev.content.parts:
                        finals.extend(p.text for p in ev.content.parts if p.text)
                return {
                    "reloaded_event_count": reloaded_count,
                    "turn_2_text": "\n".join(finals),
                }
            finally:
                await svc_2.close()

    return asyncio.run(_run())


def run_checks() -> None:
    """Verify persistent cold restart and backend error handling."""
    try:
        build_session_service("unknown")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for unknown backend")

    res = verify_sqlite_cold_restart()
    assert res["reloaded_event_count"] >= 2
    assert "Outerwear & Coats" in res["turn_2_text"]
    print("[offline] l04_3 solution checks passed:", res)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
