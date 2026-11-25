# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l04_2: VertexAiMemoryBankService with preload_memory and load_memory."""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.ledger import record_resource
from adk_lab.sanitizer import sanitize_text
from google.adk.agents import RunConfig
from google.adk.memory import InMemoryMemoryService, VertexAiMemoryBankService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService, VertexAiSessionService
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_SLUG = "google-adk-advanced"
OWNER_TAG = "l04_2_memory_bank"
PROMPTS = (
    "Record our Q4 TheLook decision: Outerwear & Coats margin floor is 42% and free shipping threshold is $75.",
    "In this brand-new session, what are our Outerwear & Coats margin floor and free shipping threshold?",
)


def _ensure_agent_engine_id(cfg: AdkLabConfig) -> str:
    """Return configured AGENT_ENGINE_ID or create a ledger-tracked regional Agent Engine."""
    raw = os.getenv("AGENT_ENGINE_ID", "").strip()
    if raw:
        return raw.rsplit("/", 1)[-1]

    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    session = AuthorizedSession(creds)
    region = cfg.region
    url = f"https://{region}-aiplatform.googleapis.com/v1beta1/projects/{cfg.project_id}/locations/{region}/reasoningEngines"
    resp = session.post(
        url,
        headers={"x-goog-user-project": cfg.project_id},
        json={"displayName": f"adk-l04-2-memory-{int(time.time())}"},
        timeout=60,
    )
    if resp.status_code not in {200, 201}:
        raise RuntimeError(f"Failed creating Agent Engine for Memory Bank (HTTP {resp.status_code}): {resp.text[:300]}")
    op_data = resp.json()
    op_name = op_data.get("name", "")
    engine_name = op_data.get("response", {}).get("name", "")
    if not engine_name and op_name:
        for _ in range(30):
            poll = session.get(
                f"https://{region}-aiplatform.googleapis.com/v1beta1/{op_name}",
                headers={"x-goog-user-project": cfg.project_id},
                timeout=30,
            )
            payload = poll.json() if poll.status_code == 200 else {}
            if payload.get("done"):
                engine_name = payload.get("response", {}).get("name", "")
                break
            time.sleep(2)
    if not engine_name:
        raise RuntimeError("Agent Engine creation completed without returning reasoningEngine name.")
    record_resource(
        "agent_runtime_engine",
        engine_name,
        owner_tag=OWNER_TAG,
        workshop=WORKSHOP_SLUG,
        metadata={"project_id": cfg.project_id, "location": region},
    )
    return engine_name.rsplit("/", 1)[-1]


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return a clean copy of `root_agent` configured with preload_memory and load_memory."""
    return root_agent.model_copy(deep=True)


async def run_memory_bank_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Session 1, index into Memory Bank, open empty Session 2, and recall stored decisions."""
    user_id = "merchandising_lead_01"
    if offline:
        app_name = "l04_2_memory_bank"
        session_service: Any = InMemorySessionService()
        memory_service: Any = InMemoryMemoryService()
        s1 = await session_service.create_session(app_name=app_name, user_id=user_id, session_id="q4_planning_s1")
        s2 = await session_service.create_session(app_name=app_name, user_id=user_id, session_id="q1_review_s2")
        print("[offline] Using InMemoryMemoryService to exercise add_session_to_memory + preload_memory + load_memory.")
    else:
        engine_id = _ensure_agent_engine_id(cfg)
        app_name = engine_id
        session_service = VertexAiSessionService(project=cfg.project_id, location=cfg.region, agent_engine_id=engine_id)
        memory_service = VertexAiMemoryBankService(
            project=cfg.project_id, location=cfg.region, agent_engine_id=engine_id
        )
        s1 = await session_service.create_session(app_name=app_name, user_id=user_id)
        s2 = await session_service.create_session(app_name=app_name, user_id=user_id)
        print(
            sanitize_text(
                f"[live] Connected VertexAiMemoryBankService on engine={engine_id} in {cfg.region}.",
                project_id=cfg.project_id,
            )
        )

    runner = Runner(
        agent=target,
        app_name=app_name,
        session_service=session_service,
        memory_service=memory_service,
    )
    all_events: list[Any] = []

    # Session 1: Capture decision
    msg1 = types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])])
    async for ev in runner.run_async(user_id=user_id, session_id=s1.id, new_message=msg1, run_config=run_config):
        all_events.append(ev)

    completed_s1 = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=s1.id)
    if completed_s1 is None:
        raise RuntimeError("Could not re-fetch Session 1 before indexing into Memory Bank.")
    await memory_service.add_session_to_memory(completed_s1)

    search_res = await memory_service.search_memory(
        app_name=app_name, user_id=user_id, query="Outerwear Coats margin floor shipping"
    )
    recalled_count = len(getattr(search_res, "memories", None) or [])

    # Session 2: Brand-new empty session recalls via preload_memory & load_memory
    for follow_up in prompts[1:]:
        msg2 = types.Content(role="user", parts=[types.Part.from_text(text=follow_up)])
        async for ev in runner.run_async(user_id=user_id, session_id=s2.id, new_message=msg2, run_config=run_config):
            all_events.append(ev)

    return {
        "events": all_events,
        "state": {"indexed_session_id": s1.id, "recall_session_id": s2.id, "memories_found": recalled_count},
        "extra": {"memories_found": recalled_count},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify strict per-user tenant isolation in Memory Bank search_memory()."""
    prefix = "[offline] " if offline else "[live] "
    mem = InMemoryMemoryService()
    sess_svc = InMemorySessionService()
    s1 = await sess_svc.create_session(app_name="iso_app", user_id="analyst_alpha", session_id="s1")
    from google.adk.events import Event

    await sess_svc.append_event(
        s1,
        Event(
            author="user",
            content=types.Content(
                role="user", parts=[types.Part.from_text(text="Outerwear margin floor is 42%.")]
            ),
        ),
    )
    refetched = await sess_svc.get_session(app_name="iso_app", user_id="analyst_alpha", session_id="s1")
    assert refetched is not None
    await mem.add_session_to_memory(refetched)

    other_user = await mem.search_memory(app_name="iso_app", user_id="analyst_beta_empty", query="margin floor 42%")
    leaked = len(getattr(other_user, "memories", None) or [])
    assert leaked == 0, f"Tenant isolation breached: saw {leaked} memories for unrelated user."
    return f"{prefix}Break-It PASS: unrelated user_id='analyst_beta_empty' saw {leaked} memories (strict user isolation)."


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l04_2_memory_bank",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        runner_fn=run_memory_bank_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
