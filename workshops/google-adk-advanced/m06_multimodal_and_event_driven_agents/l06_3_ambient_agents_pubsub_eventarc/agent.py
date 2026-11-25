# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l06_3: Ambient event-driven TheLook triage agent with idempotent trigger_delivery audit."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.cli.trigger_routes import TRIGGER_DELIVERY_STATE_KEY
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"


def record_thelook_event_audit(
    event_type: str,
    resource_uri: str,
    summary: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Record an idempotent audit entry keyed by ADK's `session.state['trigger_delivery']` metadata."""
    delivery = dict(tool_context.state.get(TRIGGER_DELIVERY_STATE_KEY) or {})
    source = str(delivery.get("source") or "direct")
    delivery_id = str(delivery.get("id") or "local-0")
    scope = str(delivery.get("subscription") or delivery.get("event_source") or "default")
    idempotency_key = f"{source}:{scope}:{delivery_id}"

    audit_log = dict(tool_context.state.get("ambient_audit") or {})
    duplicate = idempotency_key in audit_log
    if not duplicate:
        audit_log[idempotency_key] = {
            "event_type": event_type,
            "resource_uri": resource_uri,
            "summary": summary,
            "source": source,
            "delivery_id": delivery_id,
        }
        tool_context.state["ambient_audit"] = audit_log
    return {
        "idempotency_key": idempotency_key,
        "duplicate": duplicate,
        "recorded_count": len(audit_log),
        "source": source,
    }


root_agent = LlmAgent(
    name="thelook_ambient_triage_agent",
    model=MODEL_ID,
    description="TheLook unattended ambient agent triaging Pub/Sub and Eventarc push triggers idempotently.",
    instruction=(
        "ROLE:THELOOK_AMBIENT_TRIAGE Process incoming JSON Pub/Sub or Eventarc push notifications "
        "about TheLook inventory spikes or GCS batch arrivals. Always call record_thelook_event_audit "
        "to record an idempotent audit entry keyed by trigger_delivery metadata."
    ),
    tools=[record_thelook_event_audit],
)
