"""Module: callbacks_02_model_guardrails_cache / agent.py

Demonstrates model-level hooks: `before_model_callback` for response caching/short-circuiting
and `after_model_callback` for token usage telemetry.

Concepts Covered:
  - `before_model_callback`: Intercepts the raw `LlmRequest` payload right before dispatching to Gemini.
      - Can modify system instructions, append dynamic safety filters, or check caches.
      - Returning an `LlmResponse` short-circuits the model entirely, yielding sub-millisecond responses
        and zero token consumption.
  - `after_model_callback`: Intercepts the raw `LlmResponse` returned by Gemini.
      - Extracts token counts (`prompt_token_count`, `candidates_token_count`) from `usage_metadata`
        and writes them into `callback_context.state` for cost auditing.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Semantic caching layer (Redis/Valkey), token consumption chargeback per tenant,
  and prompt injection detection at the raw LLM payload boundary.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

# Simulated in-memory key-value cache for frequent queries
RESPONSE_CACHE = {
    "ping": "PONG - Fast-path cache response (LLM call was skipped!).",
    "system status": "All systems operational (99.99% uptime). Fast-path response.",
}


# =====================================================================
# 1. Pre-Model Callback: Cache Lookup & Short-Circuit
# =====================================================================
def cache_and_guardrail_before_model(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> LlmResponse | None:
  """Intercepts raw LLM requests before invoking Gemini.

  Args:
      callback_context: Context containing session state and agent name.
      llm_request: Raw request payload containing messages, tools, and configs.

  Returns:
      LlmResponse to short-circuit and satisfy request from cache, or None to call Gemini.
  """
  if not llm_request.contents:
    return None

  # Extract the newest user message from the conversation contents list
  last_part = llm_request.contents[-1].parts[-1]
  prompt_text = getattr(last_part, "text", "").strip().lower()

  if prompt_text in RESPONSE_CACHE:
    cached_reply = RESPONSE_CACHE[prompt_text]
    print(f"\n⚡ [before_model] 🎯 CACHE HIT for query '{prompt_text}'! Short-circuiting model call.")
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text=cached_reply)],
        )
    )

  print(f"\n⚡ [before_model] 💨 Cache miss for query '{prompt_text}'. Proceeding to Gemini API.")
  return None  # Return None to permit normal model execution


# =====================================================================
# 2. Post-Model Callback: Token Telemetry & Usage Extraction
# =====================================================================
def telemetry_after_model(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> LlmResponse | None:
  """Inspects the Gemini response to extract and record token usage.

  Args:
      callback_context: Context for saving telemetry into session state.
      llm_response: The response object returned by the Gemini API.

  Returns:
      None to keep response as-is, or an altered LlmResponse.
  """
  usage = getattr(llm_response, "usage_metadata", None)
  if usage:
    prompt_tokens = getattr(usage, "prompt_token_count", 0)
    candidates_tokens = getattr(usage, "candidates_token_count", 0)
    total_tokens = getattr(usage, "total_token_count", prompt_tokens + candidates_tokens)

    metrics = {
        "prompt_tokens": prompt_tokens,
        "candidates_tokens": candidates_tokens,
        "total_tokens": total_tokens,
    }
    callback_context.state["last_token_metrics"] = metrics
    print(f"📊 [after_model] Token Consumption Recorded: {metrics}")

  return None  # Return None to use response as-is


# =====================================================================
# 3. Agent Definition with Model-Level Callbacks
# =====================================================================
root_agent = LlmAgent(
    name="model_callbacks_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent demonstrating before_model caching and after_model token telemetry.",
    instruction="You are a helpful IT operations assistant. Answer technical questions clearly and concisely.",
    before_model_callback=cache_and_guardrail_before_model,
    after_model_callback=telemetry_after_model,
    # 💡 Learning Note:
    # Model callbacks receive raw LlmRequest and LlmResponse objects, allowing full inspection
    # of generation parameters, safety ratings, and raw JSON chunks.
)
