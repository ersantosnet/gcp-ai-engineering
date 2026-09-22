# ⚡ Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 10: Model Callbacks (Prompt Cache & Token Telemetry)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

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
- [Google ADK Callbacks Guide](https://adk.dev/agents/callbacks/)
- [Gemini Usage Metadata & Token Accounting](https://ai.google.dev/gemini-api/docs/tokens)
