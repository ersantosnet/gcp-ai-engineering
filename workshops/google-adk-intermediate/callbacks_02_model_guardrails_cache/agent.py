from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

# Simulated cache of frequent queries to save latency and token costs
RESPONSE_CACHE = {
    "ping": "PONG - Fast-path cache response (LLM call was skipped!).",
    "system status": "All systems operational (99.99% uptime). Fast-path response.",
}


def cache_and_guardrail_before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    """Intercepts raw LLM requests before invoking Gemini.
    
    If the user's prompt matches a cached question, returns a synthetic LlmResponse,
    completely bypassing the model call and saving latency and cost.
    """
    if not llm_request.contents:
        return None

    last_part = llm_request.contents[-1].parts[-1]
    prompt_text = getattr(last_part, "text", "").strip().lower()

    if prompt_text in RESPONSE_CACHE:
        cached_reply = RESPONSE_CACHE[prompt_text]
        print(f"[before_model_callback] CACHE HIT for query '{prompt_text}'! Short-circuiting LLM call.")
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=cached_reply)],
            )
        )

    print(f"[before_model_callback] Cache miss for query '{prompt_text}'. Proceeding to LLM.")
    return None  # Return None to allow normal model execution


def telemetry_after_model(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> LlmResponse | None:
    """Intercepts the model response to extract token usage telemetry."""
    usage = llm_response.usage_metadata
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
        print(f"[after_model_callback] Token Telemetry: {metrics}")
    
    return None  # Return None to use response as-is


root_agent = LlmAgent(
    name="model_callbacks_agent",
    model="gemini-2.5-flash",
    description="An agent demonstrating before_model and after_model callbacks for caching and token telemetry.",
    instruction="You are a helpful IT operations assistant. Answer technical questions clearly and concisely.",
    before_model_callback=cache_and_guardrail_before_model,
    after_model_callback=telemetry_after_model,
)
