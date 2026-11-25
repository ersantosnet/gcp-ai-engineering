# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l04_1: VertexAiSessionService and agentengine:// durable sessions."""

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
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService, VertexAiSessionService
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_SLUG = "google-adk-advanced"
OWNER_TAG = "l04_1_sessions"
PROMPTS = (
    "Save my region filter as US and category filter as Outerwear & Coats.",
    "List my saved TheLook reporting filters after reconnecting.",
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
        json={"displayName": f"adk-l04-1-sessions-{int(time.time())}"},
        timeout=60,
    )
    if resp.status_code not in {200, 201}:
        raise RuntimeError(f"Failed creating ephemeral Agent Engine (HTTP {resp.status_code}): {resp.text[:300]}")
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
    """Return a clean copy of `root_agent` for the 6-stage demo harness."""
    return root_agent.model_copy(deep=True)


async def run_durable_session_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Turn 1, construct a fresh Runner to simulate process restart, rehydrate via get_session, run Turn 2."""
    app_name = "l04_1_agent_runtime_sessions"
    user_id = "thelook_analyst_01"

    if offline:
        session_service: Any = InMemorySessionService()
        service_uri = f"agentengine://projects/my-project-id/locations/{cfg.region}/reasoningEngines/offline-demo-engine"
        session = await session_service.create_session(app_name=app_name, user_id=user_id, session_id="sess_turn_01")
        session_id = session.id
        print(f"[offline] Simulated Agent Runtime URI: {service_uri}")
    else:
        engine_id = _ensure_agent_engine_id(cfg)
        session_service = VertexAiSessionService(
            project=cfg.project_id,
            location=cfg.region,
            agent_engine_id=engine_id,
        )
        service_uri = f"agentengine://projects/{cfg.project_id}/locations/{cfg.region}/reasoningEngines/{engine_id}"
        session = await session_service.create_session(app_name=engine_id, user_id=user_id)
        session_id = session.id
        app_name = engine_id
        print(sanitize_text(f"[live] Connected VertexAiSessionService: {service_uri}", project_id=cfg.project_id))

    runner_1 = Runner(agent=target, app_name=app_name, session_service=session_service)
    all_events: list[Any] = []
    first_prompt = prompts[0]
    msg1 = types.Content(role="user", parts=[types.Part.from_text(text=first_prompt)])
    async for ev in runner_1.run_async(
        user_id=user_id, session_id=session_id, new_message=msg1, run_config=run_config
    ):
        all_events.append(ev)

    # Simulate process restart with a brand-new Runner (and fresh VertexAiSessionService in live mode).
    if offline:
        rehydrated_service = session_service
    else:
        rehydrated_service = VertexAiSessionService(
            project=cfg.project_id,
            location=cfg.region,
            agent_engine_id=app_name,
        )
    rehydrated = await rehydrated_service.get_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )
    if rehydrated is None:
        raise RuntimeError(f"Failed to rehydrate session `{session_id}` after restart.")

    runner_2 = Runner(agent=target, app_name=app_name, session_service=rehydrated_service)
    for follow_up in prompts[1:]:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=follow_up)])
        async for ev in runner_2.run_async(
            user_id=user_id, session_id=session_id, new_message=msg, run_config=run_config
        ):
            all_events.append(ev)

    final_session = await rehydrated_service.get_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )
    state = dict(getattr(final_session, "state", None) or {})
    return {"events": all_events, "state": state, "extra": {"service_uri": service_uri}}


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate missing session lookup returning None and stale create_session() snapshot behavior."""
    prefix = "[offline] " if offline else "[live] "
    svc = InMemorySessionService()
    created = await svc.create_session(app_name="break_it_app", user_id="u1", session_id="s1")
    missing = await svc.get_session(app_name="break_it_app", user_id="u1", session_id="does-not-exist")
    assert missing is None, "Expected non-existent session lookup to return None."

    # Mutate stored session directly via a fresh fetch to contrast with stale local snapshot.
    stored = svc.sessions["break_it_app"]["u1"]["s1"]
    stored.state["user:filter_region"] = "EMEA"
    stale_has_key = "user:filter_region" in created.state
    refetched = await svc.get_session(app_name="break_it_app", user_id="u1", session_id="s1")
    refetched_val = refetched.state.get("user:filter_region") if refetched else None
    assert not stale_has_key and refetched_val == "EMEA"
    return (
        f"{prefix}Break-It PASS: missing session -> None; stale create_session() copy missed "
        f"'user:filter_region' (present={stale_has_key}) until re-fetched via get_session() -> {refetched_val!r}."
    )


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l04_1_agent_runtime_sessions",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        runner_fn=run_durable_session_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
