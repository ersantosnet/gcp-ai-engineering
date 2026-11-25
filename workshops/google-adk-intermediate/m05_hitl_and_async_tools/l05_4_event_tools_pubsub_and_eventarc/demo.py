# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l05_4_event_tools_pubsub_and_eventarc."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.integrations.eventarc import (
    CloudEventAttributesBinding,
    EventarcCredentialsConfig,
    EventarcToolConfig,
    EventarcToolset,
)
from google.adk.runners import InMemoryRunner
from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.events import collect_tool_calls
from adk_lab.fakes import FakeEventarcClient, FakePubSubClient

if __package__:
    from .agent import BUS_ID, TriageDecision, root_agent
else:
    from agent import BUS_ID, TriageDecision, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l05_4_event_tools_pubsub_and_eventarc"
TOPIC_ID = "adk-thelook-pipeline-alerts"
SUBSCRIPTION_ID = "adk-thelook-pipeline-alerts-sub"
_OFFLINE_CLIENTS: dict[str, Any] = {}
_LIVE_TOOLSETS: list[Any] = []


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Build offline fake-backed clone or live agent with cfg.project_id and cfg.resource_region."""
    cfg.apply_warning_free_env()
    _OFFLINE_CLIENTS.clear()
    _LIVE_TOOLSETS.clear()
    if not offline:
        live_pubsub = PubSubToolset(
            tool_filter=["pull_messages", "acknowledge_messages"],
            pubsub_tool_config=PubSubToolConfig(project_id=cfg.project_id),
        )
        live_eventarc = EventarcToolset(
            tool_config=EventarcToolConfig(project_id=cfg.project_id),
            credentials_config=EventarcCredentialsConfig(
                external_access_token_key="eventarc_access_token",
            ),
        )
        live_publish = live_eventarc.create_publish_tool(
            name="publish_triage_decision",
            description="Publish a structured TheLook alert triage decision CloudEvent to Eventarc.",
            bus=f"projects/{cfg.project_id}/locations/{cfg.resource_region}/messageBuses/{BUS_ID}",
            ce_attributes_binding=CloudEventAttributesBinding(
                type="com.thelook.alert.triaged",
                source="//thelook-analyst/triage-agent",
                subject="pipeline-alert",
            ),
            payload_schema=TriageDecision,
        )
        _LIVE_TOOLSETS.extend([live_pubsub, live_eventarc])
        return LlmAgent(
            name=root_agent.name,
            model=cfg.gemini_model,
            description=root_agent.description,
            instruction=root_agent.instruction,
            tools=[live_pubsub, live_publish],
        )

    pubsub = FakePubSubClient(project=cfg.project_id)
    eventarc = FakeEventarcClient(project=cfg.project_id, location=cfg.resource_region)
    pubsub.publish(
        TOPIC_ID,
        json.dumps({"alert_id": "ALT-402", "table": "thelook_orders_copy", "drop_pct": 28.5}),
        attributes={"source": "thelook_pipeline_monitor"},
        subscription=SUBSCRIPTION_ID,
    )
    _OFFLINE_CLIENTS["pubsub"] = pubsub
    _OFFLINE_CLIENTS["eventarc"] = eventarc

    def pull_messages(subscription_name: str, max_messages: int = 5) -> dict[str, Any]:
        sub_key = subscription_name.rsplit("/", 1)[-1]
        msgs = pubsub.pull(sub_key, max_messages=max_messages)
        return {"messages": msgs, "formatted": pubsub.format_messages(msgs)}

    def acknowledge_messages(subscription_name: str, ack_ids: list[str]) -> dict[str, Any]:
        sub_key = subscription_name.rsplit("/", 1)[-1]
        count = pubsub.acknowledge(sub_key, ack_ids)
        return {"acknowledged_count": count, "ack_ids": list(ack_ids)}

    def publish_triage_decision(
        alert_id: str, severity: str, action: str, summary: str
    ) -> dict[str, Any]:
        decision = TriageDecision(
            alert_id=alert_id, severity=severity, action=action, summary=summary
        )
        record = eventarc.publish_event(
            f"projects/{cfg.project_id or 'my-project-id'}/locations/{cfg.resource_region}/messageBuses/{BUS_ID}",
            event_type="com.thelook.alert.triaged",
            source="//thelook-analyst/triage-agent",
            data=decision.model_dump(),
        )
        return {"published": True, "cloud_event": record}

    return LlmAgent(
        name=root_agent.name,
        model=cfg.gemini_model,
        description=root_agent.description,
        instruction=root_agent.instruction,
        tools=[pull_messages, acknowledge_messages, publish_triage_decision],
    )


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run pull -> acknowledge -> Eventarc publish triage flow and close toolsets cleanly."""
    initial_state: dict[str, Any] = {}
    if not offline:
        import google.auth
        from google.auth.transport.requests import Request
        from google.cloud import pubsub_v1

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        creds.refresh(Request())
        if creds.token:
            initial_state["eventarc_access_token"] = creds.token
        publisher = pubsub_v1.PublisherClient()
        topic_path = publisher.topic_path(cfg.project_id, TOPIC_ID)
        payload = json.dumps(
            {"alert_id": "ALT-402", "table": "thelook_orders_copy", "drop_pct": 28.5}
        ).encode("utf-8")
        publisher.publish(topic_path, payload, source="adk_smoke").result(timeout=15)

    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME,
        user_id="learner_01",
        session_id="triage_session",
        state=initial_state,
    )
    events: list[Any] = []
    try:
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="triage_session",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])]),
            run_config=run_config,
        ):
            events.append(ev)
    finally:
        if not offline:
            for toolset in _LIVE_TOOLSETS:
                await toolset.close()
            _LIVE_TOOLSETS.clear()

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="triage_session"
    )
    state = dict(getattr(session, "state", None) or {})
    if offline:
        pubsub_acked = len(_OFFLINE_CLIENTS["pubsub"].acked_ids) > 0
        eventarc_published = len(_OFFLINE_CLIENTS["eventarc"].published_events) > 0
    else:
        called = {c["name"] for c in collect_tool_calls(events)}
        pubsub_acked = "acknowledge_messages" in called
        eventarc_published = "publish_triage_decision" in called

    return {
        "events": events,
        "state": state,
        "extra": {
            "pubsub_acked": pubsub_acked,
            "eventarc_published": eventarc_published,
        },
    }


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: demonstrate Pub/Sub redelivery when a pulled message is NOT acknowledged."""
    if not offline:
        return (
            "[live] Break-It note: omitting acknowledge_messages causes Pub/Sub to redeliver "
            "the alert after ack_deadline_seconds (30s configured in infra/main.tf)."
        )
    ps = FakePubSubClient(project=cfg.project_id)
    ps.publish(TOPIC_ID, json.dumps({"alert_id": "ALT-999"}), subscription=SUBSCRIPTION_ID)
    first_pull = ps.pull(SUBSCRIPTION_ID, max_messages=5)
    second_pull = ps.pull(SUBSCRIPTION_ID, max_messages=5)
    if len(first_pull) != 1 or len(second_pull) != 1:
        raise AssertionError("Expected unacknowledged message to remain queued for redelivery.")
    ps.acknowledge(SUBSCRIPTION_ID, [second_pull[0]["ack_id"]])
    after_ack = ps.pull(SUBSCRIPTION_ID, max_messages=5)
    if after_ack:
        raise AssertionError(f"Expected 0 messages after ack, got {after_ack}")
    return (
        "[offline] Break-It verified: unacknowledged Pub/Sub message stayed queued across "
        "2 pulls and drained to 0 immediately after acknowledge_messages."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Pull pending alerts from adk-thelook-pipeline-alerts-sub, acknowledge them, and publish a TriageDecision CloudEvent to Eventarc."
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=(
            "aiplatform.googleapis.com",
            "pubsub.googleapis.com",
            "eventarc.googleapis.com",
        ),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
