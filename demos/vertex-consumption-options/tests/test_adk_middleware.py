"""Unit tests for ADK consumption middleware."""

import pytest
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest
from google.genai import types

from adk_middleware import (
    background_research_agent,
    create_consumption_callback,
    standard_support_agent,
    vip_orchestrator_agent,
)
from consumption_router import LatencyTolerance, WorkloadCriticality


def test_adk_callback_header_injection():
    """Verify ADK callback injects headers and updates state."""
    callback = create_consumption_callback(
        criticality=WorkloadCriticality.CRITICAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
    )

    from unittest.mock import MagicMock
    ctx = MagicMock()
    ctx.agent_name = "TestVipAgent"
    ctx.state = {}
    req = LlmRequest(
        model="gemini-2.5-flash",
        contents=[types.Content(parts=[types.Part.from_text(text="High priority user request")])],
    )

    callback(ctx, req)

    # Assert session state recorded tier
    assert ctx.state.get("consumption_tier") == "priority_paygo"
    headers = ctx.state.get("consumption_headers", {})
    assert headers.get("X-Vertex-AI-LLM-Shared-Request-Type") == "priority"

    # Assert request config contains injected headers
    assert req.config is not None
    assert req.config.http_options is not None
    assert req.config.http_options.headers["X-Vertex-AI-LLM-Shared-Request-Type"] == "priority"


def test_exemplar_agents_configured():
    """Verify pre-configured exemplar agents have valid callbacks."""
    assert vip_orchestrator_agent.before_model_callback is not None
    assert standard_support_agent.before_model_callback is not None
    assert background_research_agent.before_model_callback is not None
