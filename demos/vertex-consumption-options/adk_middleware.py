"""Google ADK Middleware & Callbacks for Vertex AI Consumption Options.

Enables Google ADK multi-agent systems to dynamically inject consumption tier
headers (Priority PayGo, Flex PayGo, Standard PayGo, or Provisioned Throughput)
into underlying Gemini model calls via `before_model_callback`.
"""

from __future__ import annotations

import logging
from typing import Optional

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

from consumption_client import (
    ConsumptionTier,
    build_consumption_headers,
)
from consumption_router import (
    EnterpriseConsumptionRouter,
    LatencyTolerance,
    WorkloadCriticality,
    WorkloadMetadata,
)

logger = logging.getLogger("adk_consumption_middleware")


def create_consumption_callback(
    criticality: WorkloadCriticality = WorkloadCriticality.NORMAL,
    latency_tolerance: LatencyTolerance = LatencyTolerance.INTERACTIVE,
    has_pt_reservation: bool = False,
):
    """Factory creating an ADK `before_model_callback` tailored to specific agent roles."""
    router = EnterpriseConsumptionRouter()

    def before_model_consumption_callback(
        callback_context: CallbackContext,
        llm_request: LlmRequest,
    ) -> Optional[LlmResponse]:
        """Intercepts ADK model invocation and injects consumption tier headers."""
        # Extract user text
        user_text = ""
        if llm_request.contents:
            last_content = llm_request.contents[-1]
            if last_content.parts:
                user_text = " ".join(
                    getattr(p, "text", "") for p in last_content.parts if getattr(p, "text", None)
                )

        agent_name = getattr(callback_context, "agent_name", "Agent")
        workload = WorkloadMetadata(
            task_name=f"ADK-{agent_name}",
            criticality=criticality,
            latency_tolerance=latency_tolerance,
            has_pt_reservation=has_pt_reservation,
        )

        decision = router.route(workload)
        headers = build_consumption_headers(decision.selected_tier)

        # Attach telemetry to ADK session state
        callback_context.state["consumption_tier"] = decision.selected_tier.value
        callback_context.state["consumption_headers"] = headers
        callback_context.state["consumption_rationale"] = decision.rationale

        # Inject headers into llm_request configuration
        if not hasattr(llm_request, "config") or llm_request.config is None:
            llm_request.config = types.GenerateContentConfig()

        if not hasattr(llm_request.config, "http_options") or llm_request.config.http_options is None:
            llm_request.config.http_options = types.HttpOptions(headers=headers)
        else:
            if llm_request.config.http_options.headers is None:
                llm_request.config.http_options.headers = {}
            llm_request.config.http_options.headers.update(headers)

        logger.info(
            f"ADK Agent '{callback_context.agent_name}' configured with tier: {decision.selected_tier.value}"
        )
        return None

    return before_model_consumption_callback


# ============================================================================
# Exemplar Multi-Agent Team Using Distinct Consumption Tiers
# ============================================================================

# 1. VIP Customer Orchestrator -> Priority PayGo (~1.8x premium, high availability)
vip_orchestrator_agent = LlmAgent(
    name="VIPOrchestratorAgent",
    model="gemini-2.5-flash",
    description="High-priority conversational agent for revenue-critical VIP workflows.",
    instruction="You are the VIP Customer Executive. Respond with urgency and absolute precision.",
    before_model_callback=create_consumption_callback(
        criticality=WorkloadCriticality.CRITICAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
    ),
)

# 2. Standard Service Agent -> Standard PayGo (1.0x baseline, Dynamic Shared Quota)
standard_support_agent = LlmAgent(
    name="StandardSupportAgent",
    model="gemini-2.5-flash",
    description="General conversational support agent for standard user traffic.",
    instruction="You are the standard customer support specialist. Answer queries helpfully.",
    before_model_callback=create_consumption_callback(
        criticality=WorkloadCriticality.NORMAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
    ),
)

# 3. Background Deep Research Agent -> Flex PayGo (0.5x / 50% discount)
background_research_agent = LlmAgent(
    name="BackgroundResearchAgent",
    model="gemini-2.5-pro",
    description="Offline deep-research analyst for synthesis and document reports.",
    instruction="You are the offline research analyst. Perform comprehensive multi-paragraph synthesis.",
    before_model_callback=create_consumption_callback(
        criticality=WorkloadCriticality.LOW,
        latency_tolerance=LatencyTolerance.RELAXED,
    ),
)
