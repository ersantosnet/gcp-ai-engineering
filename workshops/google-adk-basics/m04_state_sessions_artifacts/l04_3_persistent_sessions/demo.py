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
"""Lesson l04_3 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.integrations.firestore import FirestoreSessionService
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.cloud import firestore
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeFirestoreClient
from adk_lab.ledger import mark_resource_status, record_resource

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l04_3_persistent_sessions"
USER_ID = "analyst_elena"
OWNER_TAG = "basics:l04_3"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_persistent_cold_restart(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Prove conversation events survive a full Runner/SessionService cold restart."""
    turn_1_prompt = prompts[0]
    turn_2_prompt = prompts[1] if len(prompts) > 1 else "Which TheLook category do I own?"
    all_events: list[Any] = []

    if offline:
        fake_fs = FakeFirestoreClient(project=cfg.project_id or "my-project-id", database="adk-basics-sessions")
        print(fake_fs.set_doc("adk-session", "demo_cold_restart", {"category": "Outerwear & Coats", "quarter": "Q4"}))
        doc = fake_fs.get_doc("adk-session", "demo_cold_restart")
        assert doc is not None and doc["category"] == "Outerwear & Coats"
        print(fake_fs.format_usage())

        with tempfile.TemporaryDirectory(prefix="adk_l04_3_") as tmp_dir:
            db_url = f"sqlite+aiosqlite:///{Path(tmp_dir) / 'sessions.db'}"
            svc_1 = DatabaseSessionService(db_url=db_url)
            try:
                runner_1 = Runner(app_name=APP_NAME, agent=target, session_service=svc_1)
                await svc_1.create_session(app_name=APP_NAME, user_id=USER_ID, session_id="cold_restart_01")
                msg_1 = types.Content(role="user", parts=[types.Part.from_text(text=turn_1_prompt)])
                async for ev in runner_1.run_async(
                    user_id=USER_ID,
                    session_id="cold_restart_01",
                    new_message=msg_1,
                    run_config=run_config,
                ):
                    all_events.append(ev)
            finally:
                await svc_1.close()

            # Cold restart: brand-new DatabaseSessionService & Runner reading persisted SQLite DB
            svc_2 = DatabaseSessionService(db_url=db_url)
            try:
                reloaded = await svc_2.get_session(
                    app_name=APP_NAME,
                    user_id=USER_ID,
                    session_id="cold_restart_01",
                )
                assert reloaded is not None and len(reloaded.events) >= 2
                print(f"[offline] Cold restart reloaded {len(reloaded.events)} event(s) via DatabaseSessionService(db_url=...).")
                runner_2 = Runner(app_name=APP_NAME, agent=target, session_service=svc_2)
                msg_2 = types.Content(role="user", parts=[types.Part.from_text(text=turn_2_prompt)])
                async for ev in runner_2.run_async(
                    user_id=USER_ID,
                    session_id="cold_restart_01",
                    new_message=msg_2,
                    run_config=run_config,
                ):
                    all_events.append(ev)
                final_session = await svc_2.get_session(
                    app_name=APP_NAME,
                    user_id=USER_ID,
                    session_id="cold_restart_01",
                )
                assert final_session is not None
                return {
                    "events": all_events,
                    "state": dict(final_session.state),
                    "extra": {"reloaded_events_before_turn_2": len(reloaded.events)},
                }
            finally:
                await svc_2.close()

    # Live default: FirestoreSessionService against named database `adk-basics-sessions`
    db_id = os.getenv("FIRESTORE_DATABASE_ID", "adk-basics-sessions")
    session_id = f"l04_3_{uuid.uuid4().hex[:8]}"
    doc_path = f"adk-session/{APP_NAME}/users/{USER_ID}/sessions/{session_id}"
    record_resource(
        "firestore_session_doc",
        doc_path,
        owner_tag=OWNER_TAG,
        workshop="google-adk-basics",
        metadata={"project_id": cfg.project_id, "database": db_id},
    )

    client_1 = firestore.AsyncClient(project=cfg.project_id, database=db_id)
    try:
        svc_1 = FirestoreSessionService(client=client_1)
        runner_1 = Runner(app_name=APP_NAME, agent=target, session_service=svc_1)
        await svc_1.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
        msg_1 = types.Content(role="user", parts=[types.Part.from_text(text=turn_1_prompt)])
        async for ev in runner_1.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=msg_1,
            run_config=run_config,
        ):
            all_events.append(ev)
    finally:
        client_1.close()

    keep_flag = "--keep" in sys.argv
    client_2 = firestore.AsyncClient(project=cfg.project_id, database=db_id)
    try:
        svc_2 = FirestoreSessionService(client=client_2)
        reloaded = await svc_2.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
        assert reloaded is not None and len(reloaded.events) >= 2
        print(f"[live] Cold restart reloaded {len(reloaded.events)} Firestore event(s) from database `{db_id}`.")
        runner_2 = Runner(app_name=APP_NAME, agent=target, session_service=svc_2)
        msg_2 = types.Content(role="user", parts=[types.Part.from_text(text=turn_2_prompt)])
        async for ev in runner_2.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=msg_2,
            run_config=run_config,
        ):
            all_events.append(ev)
        final_session = await svc_2.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
        final_state = dict(final_session.state) if final_session else {}
        if not keep_flag:
            await svc_2.delete_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
            mark_resource_status("firestore_session_doc", doc_path, "DELETED", expected_owner_tag=OWNER_TAG)
        return {
            "events": all_events,
            "state": final_state,
            "extra": {"firestore_database": db_id, "reloaded_events_before_turn_2": len(reloaded.events)},
        }
    finally:
        client_2.close()


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove passing an invalid URI keyword to `DatabaseSessionService` fails because `db_url` is required."""
    _ = (cfg, offline)
    try:
        DatabaseSessionService(connection_uri="sqlite+aiosqlite:///:memory:")  # type: ignore[call-arg]
    except (ValueError, TypeError) as exc:
        return (
            f"Expected {type(exc).__name__} caught for unrecognized `connection_uri=`: {exc} "
            "Always use `DatabaseSessionService(db_url=...)` and "
            "`adk migrate session --source_db_url ... --dest_db_url ...`."
        )
    raise AssertionError("Expected ValueError/TypeError when omitting required db_url= keyword")


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Remember that I own the Outerwear & Coats category for Q4.",
            "Which TheLook category do I own?",
        ],
        owner_tag=OWNER_TAG,
        runner_fn=run_persistent_cold_restart,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "firestore.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
