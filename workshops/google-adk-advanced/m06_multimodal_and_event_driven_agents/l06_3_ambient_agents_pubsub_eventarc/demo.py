# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l06_3: Real ADK 2.15 TriggerRouter (/trigger/pubsub & /trigger/eventarc)."""

from __future__ import annotations

import base64
import json
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeEventarcClient, FakePubSubClient
from adk_lab.ledger import record_resource
from adk_lab.sanitizer import sanitize_text
from fastapi import HTTPException, Request
from google.adk.agents import RunConfig
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.cli.utils.base_agent_loader import BaseAgentLoader
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_SLUG = "google-adk-advanced"
APP_NAME = "l06_3_ambient_agents_pubsub_eventarc"
OWNER_TAG = "l06_3_ambient"
DEMO_BEARER_TOKEN = "demo-oidc-verified-token"
PROMPTS = (
    '{"event_type": "thelook.inventory.spike", "resource_uri": "gs://thelook/batches/q4.parquet", "summary": "Outerwear stock below 15%"}',
)


class _LoadedAgentAdapter(BaseAgentLoader):
    """Supplies the prepared (live or ScriptedLlm-patched) agent to ADK's TriggerRouter."""

    def __init__(self, app_name: str, agent_obj: Any) -> None:
        self._app_name = app_name
        self._agent = agent_obj

    def load_agent(self, agent_name: str) -> Any:
        return self._agent

    def list_agents(self) -> list[str]:
        return [self._app_name]

    def list_agents_detailed(self) -> list[dict[str, Any]]:
        return [{"name": self._app_name, "root_agent_name": self._agent.name}]


def _demo_oidc_verifier(request: Request) -> None:
    """Enforce Bearer token presence just like ADK's GoogleOidcVerifier in production."""
    auth = request.headers.get("authorization", "")
    if auth != f"Bearer {DEMO_BEARER_TOKEN}":
        raise HTTPException(status_code=401, detail="Missing or invalid OIDC bearer token.")


def _publish_and_pull_live_pubsub(cfg: AdkLabConfig, payload: dict[str, Any]) -> dict[str, Any]:
    """Publish and pull a real Pub/Sub message using a temporary ledger-tracked topic & subscription."""
    from google.cloud import pubsub_v1

    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()
    suffix = int(time.time())
    topic_id = f"adk-l06-3-smoke-{suffix}"
    sub_id = f"{topic_id}-sub"
    topic_path = publisher.topic_path(cfg.project_id, topic_id)
    sub_path = subscriber.subscription_path(cfg.project_id, sub_id)

    publisher.create_topic(request={"name": topic_path})
    record_resource(
        "pubsub_topic",
        topic_path,
        owner_tag=OWNER_TAG,
        workshop=WORKSHOP_SLUG,
        metadata={"project_id": cfg.project_id, "location": cfg.region},
    )
    subscriber.create_subscription(request={"name": sub_path, "topic": topic_path})
    record_resource(
        "pubsub_subscription",
        sub_path,
        owner_tag=OWNER_TAG,
        workshop=WORKSHOP_SLUG,
        metadata={"project_id": cfg.project_id, "location": cfg.region},
    )
    msg_id = publisher.publish(topic_path, json.dumps(payload).encode("utf-8"), source="thelook").result(timeout=30)
    pull_resp = subscriber.pull(request={"subscription": sub_path, "max_messages": 1}, timeout=30)
    ack_ids = [rm.ack_id for rm in pull_resp.received_messages]
    if ack_ids:
        subscriber.acknowledge(request={"subscription": sub_path, "ack_ids": ack_ids})
    print(sanitize_text(f"[live] Published & acked Pub/Sub message {msg_id} via {topic_id}.", project_id=cfg.project_id))
    return {"message_id": str(msg_id), "subscription": sub_path, "acked": bool(ack_ids)}


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return a clean copy of `root_agent`."""
    return root_agent.model_copy(deep=True)


async def run_ambient_trigger_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Exercise real ADK 2.15 TriggerRouter (/trigger/pubsub & /trigger/eventarc) + OIDC guard."""
    fastapi_app = get_fast_api_app(
        agents_dir=str(LESSON_DIR.parent),
        agent_loader=_LoadedAgentAdapter(APP_NAME, target),
        web=False,
        session_service_uri="memory://",
        artifact_service_uri="memory://",
        memory_service_uri="memory://",
        use_local_storage=False,
        trigger_sources=["pubsub", "eventarc"],
        trigger_auth_verifier=_demo_oidc_verifier,
        max_llm_calls=run_config.max_llm_calls,
    )

    spike_payload = json.loads(prompts[0])
    encoded = base64.b64encode(json.dumps(spike_payload).encode("utf-8")).decode("ascii")
    pubsub_acked = False
    eventarc_published = False

    if offline:
        ps = FakePubSubClient(project=cfg.project_id or "my-project-id")
        ea = FakeEventarcClient(project=cfg.project_id or "my-project-id", location=cfg.region)
        topic = os.getenv("AMBIENT_PUBSUB_TOPIC", "").strip() or "adk-thelook-ambient-events"
        sub = f"{topic}-sub"
        msg_id = ps.publish(topic, json.dumps(spike_payload), attributes={"source": "thelook"}, subscription=sub)
        pulled = ps.pull(sub, max_messages=1)
        pubsub_acked = ps.acknowledge(sub, [m["ack_id"] for m in pulled]) == 1
        ea.publish_event(
            "adk-thelook-ambient-bus",
            event_type="google.cloud.storage.object.v1.finalized",
            source="//storage.googleapis.com/projects/_/buckets/thelook",
            data=spike_payload,
        )
        eventarc_published = len(ea.published_events) == 1
        sub_path = f"projects/my-project-id/subscriptions/{sub}"
    else:
        live_ps = _publish_and_pull_live_pubsub(cfg, spike_payload)
        msg_id = live_ps["message_id"]
        sub_path = live_ps["subscription"]
        pubsub_acked = live_ps["acked"]

    headers = {"Authorization": f"Bearer {DEMO_BEARER_TOKEN}"}
    pubsub_body = {
        "message": {"data": encoded, "messageId": msg_id, "attributes": {"source": "thelook"}},
        "subscription": sub_path,
    }
    eventarc_body = {
        "id": "ce-thelook-001",
        "source": "//storage.googleapis.com/projects/_/buckets/thelook",
        "type": "google.cloud.storage.object.v1.finalized",
        "specversion": "1.0",
        "data": spike_payload,
    }

    async with (
        fastapi_app.router.lifespan_context(fastapi_app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=fastapi_app),
            base_url="http://127.0.0.1",
        ) as client,
    ):
        unauth = await client.post(f"/apps/{APP_NAME}/trigger/pubsub", json=pubsub_body)
        assert unauth.status_code == 401, f"Expected 401 without OIDC token, got {unauth.status_code}"

        ps_resp = await client.post(f"/apps/{APP_NAME}/trigger/pubsub", json=pubsub_body, headers=headers)
        assert ps_resp.status_code == 200 and ps_resp.json().get("status") == "success", ps_resp.text

        ea_resp = await client.post(f"/apps/{APP_NAME}/trigger/eventarc", json=eventarc_body, headers=headers)
        assert ea_resp.status_code == 200 and ea_resp.json().get("status") == "success", ea_resp.text

    # Also collect direct Runner events for Stage 4 inspection table and state verification.
    runner = InMemoryRunner(agent=target, app_name=APP_NAME)
    await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id="pubsub-caller",
        session_id="inspect_sess",
        state={"trigger_delivery": {"source": "pubsub", "id": msg_id, "subscription": sub_path}},
    )
    events: list[Any] = []
    msg = types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])])
    async for ev in runner.run_async(
        user_id="pubsub-caller", session_id="inspect_sess", new_message=msg, run_config=run_config
    ):
        events.append(ev)
    sess = await runner.session_service.get_session(app_name=APP_NAME, user_id="pubsub-caller", session_id="inspect_sess")
    state = dict(getattr(sess, "state", None) or {})
    state["trigger_http_checks"] = {"unauth_401": True, "pubsub_200": True, "eventarc_200": True}
    return {
        "events": events,
        "state": state,
        "extra": {"pubsub_acked": pubsub_acked, "eventarc_published": eventarc_published},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify ADK 2.15 rejects trigger_sources=['pubsub'] when OIDC audience & verifier are both omitted."""
    prefix = "[offline] " if offline else "[live] "
    try:
        get_fast_api_app(
            agents_dir=str(LESSON_DIR.parent),
            web=False,
            session_service_uri="memory://",
            use_local_storage=False,
            trigger_sources=["pubsub"],
        )
    except ValueError as exc:
        return f"{prefix}Break-It PASS: get_fast_api_app(trigger_sources=['pubsub']) without OIDC raised ValueError: {exc}"
    raise AssertionError("Expected ValueError when trigger_sources is enabled without OIDC auth.")


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        runner_fn=run_ambient_trigger_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "pubsub.googleapis.com"),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
