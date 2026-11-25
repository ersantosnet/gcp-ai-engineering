# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_1: Structured Cloud Logging lifecycle callbacks and maintenance short-circuit."""

from __future__ import annotations

import os
import time
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, log_sink: Any = None) -> None:
    """Inject an optional structured log sink (used by demos and unit tests)."""
    if log_sink is None:
        _CLIENTS.pop("log_sink", None)
    else:
        _CLIENTS["log_sink"] = log_sink


def _emit_log(payload: dict[str, Any]) -> None:
    """Write a structured audit record to the injected sink or Google Cloud Logging."""
    sink = _CLIENTS.get("log_sink")
    if sink is not None:
        sink(payload)
        return
    from google.cloud import logging as cloud_logging

    client = cloud_logging.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    logger = client.logger("adk_thelook_lifecycle")
    logger.log_struct(payload, severity=str(payload.get("severity", "INFO")))


def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
    """Record turn start timestamp, enforce maintenance short-circuit, and emit audit log."""
    callback_context.state["turn_start_time"] = time.time()
    if callback_context.state.get("maintenance_mode"):
        _emit_log(
            {
                "event": "agent_short_circuited",
                "severity": "WARNING",
                "agent": callback_context.agent_name,
                "invocation_id": callback_context.invocation_id,
            }
        )
        return types.Content(
            role="model",
            parts=[types.Part.from_text(text="TheLook analytics agent is in maintenance mode.")],
        )
    _emit_log(
        {
            "event": "agent_start",
            "severity": "INFO",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
        }
    )
    return None


def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
    """Compute per-turn duration, update session counters, and emit completion log."""
    start_ts = float(callback_context.state.get("turn_start_time", time.time()))
    duration_sec = round(max(0.0, time.time() - start_ts), 4)
    callback_context.state["last_run_duration_sec"] = duration_sec
    callback_context.state["lifecycle_log_count"] = (
        int(callback_context.state.get("lifecycle_log_count", 0)) + 1
    )
    _emit_log(
        {
            "event": "agent_end",
            "severity": "INFO",
            "agent": callback_context.agent_name,
            "invocation_id": callback_context.invocation_id,
            "duration_sec": duration_sec,
        }
    )
    return None


root_agent = LlmAgent(
    name="thelook_lifecycle_agent",
    model=MODEL_ID,
    description="TheLook e-commerce KPI analyst with Cloud Logging lifecycle callbacks.",
    instruction=(
        "ROLE:LIFECYCLE_ANALYST You are a TheLook e-commerce KPI analyst. "
        "Give a concise 2-sentence executive answer."
    ),
    before_agent_callback=on_before_agent,
    after_agent_callback=on_after_agent,
)
