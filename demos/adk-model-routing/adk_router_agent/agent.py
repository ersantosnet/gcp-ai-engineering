"""Google ADK Model Routing Agents (`adk_router_agent/agent.py`).

Demonstrates how Google ADK routes incoming queries across the three Gemini model tiers:
  1. `GeminiFlashLiteAgent` (`gemini-2.5-flash-lite`) — Classification, extraction, translation
  2. `GeminiFlashAgent`     (`gemini-2.5-flash`)      — General conversation, writing, summarisation
  3. `GeminiProAgent`       (`gemini-2.5-pro`)        — Complex reasoning, code gen, deep analysis

Supports all three routing patterns:
  - Pattern 1: `rule_based` (`RuleBasedRouter` — `< 1ms` regex/keyword/length rules)
  - Pattern 2: `llm_based`  (`LLMBasedRouter` — `500ms+` dedicated router LLM call)
  - Pattern 3: `semantic`   (`SemanticVectorRouter` — `~5ms` vector cosine similarity via `gemini-embedding-001`)
"""

from __future__ import annotations

import time
from typing import Any
import uuid

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest
from google.adk.models import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from data.synthetic_queries import MODEL_FLASH
from data.synthetic_queries import MODEL_FLASH_LITE
from data.synthetic_queries import MODEL_PRO
from routers import LLMBasedRouter
from routers import RouteDecision
from routers import RuleBasedRouter
from routers import SemanticVectorRouter
from routers.base import get_genai_client

# Ensure Vertex AI environment variables are initialized before ADK Runner starts
get_genai_client()

# Shared router singletons (so the 24x3072 Semantic Vector index is built once and reused)
RULE_ROUTER = RuleBasedRouter()
LLM_ROUTER = LLMBasedRouter()
SEMANTIC_ROUTER = SemanticVectorRouter()

# ============================================================================
# 1. Three Tiered Google ADK Specialist Agents
# ============================================================================
flash_lite_agent = LlmAgent(
    name="GeminiFlashLiteAgent",
    model=MODEL_FLASH_LITE,
    description=(
        "Fastest, lowest-cost Gemini 2.5 Flash-Lite specialist for classification, "
        "entity/JSON extraction, tagging, and language translation."
    ),
    instruction=(
        "You are `GeminiFlashLiteAgent` running on `gemini-2.5-flash-lite`. "
        "Provide ultra-concise, accurate classification, extraction, or translation outputs directly in text."
    ),
)

flash_agent = LlmAgent(
    name="GeminiFlashAgent",
    model=MODEL_FLASH,
    description=(
        "Balanced Gemini 2.5 Flash specialist for general conversation, email drafting, "
        "rewriting, and summarizing meeting notes or documents."
    ),
    instruction=(
        "You are `GeminiFlashAgent` running on `gemini-2.5-flash`. "
        "Deliver clear, well-structured summaries, emails, and explanations in 4-6 lines directly in text."
    ),
)

pro_agent = LlmAgent(
    name="GeminiProAgent",
    model=MODEL_PRO,
    description=(
        "Deep-reasoning Gemini 2.5 Pro specialist for distributed systems architecture, "
        "formal mathematical/game-theoretic proofs, and production code generation."
    ),
    instruction=(
        "You are `GeminiProAgent` running on `gemini-2.5-pro`. "
        "Provide rigorous technical reasoning, architectural trade-offs, or concise code directly in text (8-10 lines max)."
    ),
)

TIER_AGENT_MAP: dict[str, LlmAgent] = {
    MODEL_FLASH_LITE: flash_lite_agent,
    MODEL_FLASH: flash_agent,
    MODEL_PRO: pro_agent,
}


# ============================================================================
# 2. ADK `before_model_callback` Dynamic Model Router (for `adk web`)
# ============================================================================
def semantic_routing_before_model_callback(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
  """Intercepts the prompt before model invocation, runs the Semantic Vector Router, and records telemetry."""
  user_text = ""
  if llm_request.contents:
    last_content = llm_request.contents[-1]
    if last_content.parts:
      user_text = " ".join(
          p.text for p in last_content.parts if getattr(p, "text", None)
      )

  if user_text:
    decision = SEMANTIC_ROUTER.route(user_text)
    callback_context.state["last_routing_decision"] = decision.model_dump()
    if hasattr(llm_request, "model"):
      llm_request.model = decision.selected_model
  return None


root_agent = LlmAgent(
    name="AdkSemanticModelRouterCoordinator",
    model=MODEL_FLASH,
    description=(
        "Google ADK Model Router that dynamically routes each query to Gemini 2.5 Flash-Lite, "
        "Gemini 2.5 Flash, or Gemini 2.5 Pro using Semantic Vector Routing (`gemini-embedding-001`)."
    ),
    instruction=(
        "You are the Google ADK Adaptive Model Router. Answer the user's request concisely "
        "and mention which Gemini model tier (`gemini-2.5-flash-lite`, `gemini-2.5-flash`, or `gemini-2.5-pro`) "
        "was selected for the task."
    ),
    before_model_callback=semantic_routing_before_model_callback,
)


def get_router_by_pattern(pattern: str):
  norm = pattern.lower().strip()
  if norm in ("rule", "rule_based", "rule-based"):
    return RULE_ROUTER
  if norm in ("llm", "llm_based", "llm-based"):
    return LLM_ROUTER
  return SEMANTIC_ROUTER


async def execute_routed_adk_query(
    prompt: str,
    pattern: str = "semantic",
    execute_generation: bool = True,
) -> dict[str, Any]:
  """Routes `prompt` using `pattern` (`rule_based`, `llm_based`, or `semantic`) and runs the chosen ADK `LlmAgent`."""
  router = get_router_by_pattern(pattern)
  decision: RouteDecision = router.route(prompt)
  target_agent = TIER_AGENT_MAP[decision.selected_model]

  generation_text = ""
  generation_latency_ms = 0.0

  if execute_generation:
    t0 = time.perf_counter()
    session_service = InMemorySessionService()
    session_id = f"sess-{uuid.uuid4().hex[:8]}"
    await session_service.create_session(
        app_name="adk_model_routing_app",
        user_id="demo_user",
        session_id=session_id,
    )
    runner = Runner(
        app_name="adk_model_routing_app",
        agent=target_agent,
        session_service=session_service,
    )
    msg = types.Content(role="user", parts=[types.Part(text=prompt)])
    async for event in runner.run_async(
        user_id="demo_user", session_id=session_id, new_message=msg
    ):
      if event.is_final_response and event.content and event.content.parts:
        generation_text = "\n".join(
            p.text for p in event.content.parts if getattr(p, "text", None)
        )
    generation_latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

  return {
      "prompt": prompt,
      "pattern": decision.pattern_id,
      "decision": decision.model_dump(),
      "adk_agent_name": target_agent.name,
      "routed_model_id": decision.selected_model,
      "generation_latency_ms": generation_latency_ms,
      "agent_response": generation_text,
  }
