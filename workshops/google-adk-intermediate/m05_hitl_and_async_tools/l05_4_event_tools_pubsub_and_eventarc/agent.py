# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_4: Event-driven alert triage with PubSubToolset and EventarcToolset."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.integrations.eventarc import (
    CloudEventAttributesBinding,
    EventarcCredentialsConfig,
    EventarcToolConfig,
    EventarcToolset,
)
from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset
from pydantic import BaseModel, Field

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
LOCATION = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "us-central1"
BUS_ID = os.getenv("EVENTARC_BUS_ID", "adk-thelook-triage-bus")


class TriageDecision(BaseModel):
    """Structured CloudEvent payload published to the Eventarc triage bus."""

    alert_id: str = Field(description="Alert identifier extracted from Pub/Sub message.")
    severity: str = Field(description="Triage severity: CRITICAL, WARNING, or INFO.")
    action: str = Field(description="Recommended remediation action.")
    summary: str = Field(description="One-sentence triage summary for downstream subscribers.")


pubsub_toolset = PubSubToolset(
    tool_filter=["pull_messages", "acknowledge_messages"],
    pubsub_tool_config=PubSubToolConfig(project_id=PROJECT_ID),
)

eventarc_toolset = EventarcToolset(
    tool_config=EventarcToolConfig(project_id=PROJECT_ID),
    credentials_config=EventarcCredentialsConfig(
        external_access_token_key="eventarc_access_token",
    ),
)

publish_triage_decision = eventarc_toolset.create_publish_tool(
    name="publish_triage_decision",
    description="Publish a structured TheLook alert triage decision CloudEvent to Eventarc.",
    bus=f"projects/{PROJECT_ID}/locations/{LOCATION}/messageBuses/{BUS_ID}",
    ce_attributes_binding=CloudEventAttributesBinding(
        type="com.thelook.alert.triaged",
        source="//thelook-analyst/triage-agent",
        subject="pipeline-alert",
    ),
    payload_schema=TriageDecision,
)

root_agent = LlmAgent(
    name="thelook_event_triage_agent",
    model=MODEL_ID,
    description="TheLook event triage agent pulling Pub/Sub alerts and publishing Eventarc CloudEvents.",
    instruction=(
        "ROLE:EVENT_TRIAGE_AGENT Pull pending pipeline alerts from subscription "
        "adk-thelook-pipeline-alerts-sub using pull_messages, acknowledge processed messages "
        "with acknowledge_messages, and publish a typed TriageDecision via publish_triage_decision."
    ),
    tools=[pubsub_toolset, publish_triage_decision],
)
