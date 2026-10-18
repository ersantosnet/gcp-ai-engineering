# ⚡ Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **⚡ Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **⚡ Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **⚡ Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

While agent and tool callbacks intercept higher-level workflow operations, **Model Callbacks** (`before_model_callback` and `after_model_callback`) hook directly into the raw network boundary with Google Gemini.

---

## 🌟 Concept & Motivation

In enterprise agent applications, model calls are the primary source of latency and financial cost:
1. **`before_model_callback(callback_context, llm_request)`**:
   - Fires immediately before the HTTP request is dispatched to Gemini.
   - Inspects `llm_request.contents` to enforce prompt safety guardrails.
   - **Short-circuiting**: Returning an `LlmResponse` completely skips the model API call (ideal for semantic caches, FAQ fast-paths, and hard-coded responses).
2. **`after_model_callback(callback_context, llm_response)`**:
   - Fires immediately after receiving the response from Gemini.
   - Inspects `llm_response.usage_metadata` (`prompt_token_count`, `candidates_token_count`, `total_token_count`) to track operational token costs in real-time.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Runner as ADK Runner
    participant Agent as root_agent (LlmAgent)
    participant BeforeCB as before_model_callback
    participant Gemini as Gemini 2.5 Flash
    participant AfterCB as after_model_callback

    rect rgb(240, 255, 240)
        Note over User, Gemini: Case A: Cache Hit (e.g., "ping")
        User->>Runner: "ping"
        Runner->>Agent: Process query
        Agent->>BeforeCB: Inspects llm_request
        BeforeCB-->>Agent: Returns synthetic LlmResponse("PONG")
        Note over Agent, Gemini: Model call is short-circuited!
        Agent-->>User: "PONG - Fast-path cache response"
    end

    rect rgb(240, 248, 255)
        Note over User, Gemini: Case B: Cache Miss (Normal LLM Call)
        User->>Runner: "Explain process vs thread"
        Runner->>Agent: Process query
        Agent->>BeforeCB: Inspects llm_request -> Cache Miss (Returns None)
        Agent->>Gemini: Dispatches full prompt to Gemini
        Gemini-->>Agent: Generates answer + usage_metadata
        Agent->>AfterCB: Intercepts llm_response
        Note over AfterCB: Logs prompt_tokens & candidate_tokens to session.state
        AfterCB-->>Agent: Returns None (keep response as-is)
        Agent-->>User: Final Explanation
    end
```

---

## 🔍 Code Walkthrough

### 1. The Model Callbacks (`agent.py`)
```python
def cache_and_guardrail_before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    prompt_text = llm_request.contents[-1].parts[-1].text.strip().lower()
    
    if prompt_text in RESPONSE_CACHE:
        # Override and short-circuit LLM call
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=RESPONSE_CACHE[prompt_text])],
            )
        )
    return None  # Normal LLM execution

def telemetry_after_model(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> LlmResponse | None:
    usage = llm_response.usage_metadata
    if usage:
        callback_context.state["last_token_metrics"] = {
            "prompt_tokens": usage.prompt_token_count,
            "candidates_tokens": usage.candidates_token_count,
        }
    return None
```

### 2. Standalone Execution (`agent_noweb.py`)
```python
# Demo 1: Trigger cache hit
await query_agent(runner, "ping")
# Prints cache hit message and skips Gemini API turn!

# Demo 2: Trigger model turn and inspect logged telemetry
await query_agent(runner, "What is the difference between a process and a thread?")
print("Logged Session Token Metrics:", session.state.get("last_token_metrics"))
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
Watch the terminal logs as cache hits short-circuit instantly!

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Returning an `LlmResponse` in `before_model_callback` bypasses the model call completely.
- Use `after_model_callback` to feed cost-accounting and observability systems (e.g. Cloud Monitoring, BigQuery).
- Always return `None` when you want default pipeline execution to proceed.

---

## 📚 Official Documentation Links
- [Google ADK Callbacks Guide](https://adk.dev/context/)
- [Gemini Usage Metadata & Token Accounting](https://ai.google.dev/gemini-api/docs/tokens)
