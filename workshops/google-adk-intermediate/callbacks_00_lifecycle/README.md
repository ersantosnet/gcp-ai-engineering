# ⏱️ Lesson: Agent Lifecycle Callbacks (`before_agent_callback` & `after_agent_callback`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson: Agent Lifecycle Callbacks (`before_agent_callback` & `after_agent_callback`)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson: Agent Lifecycle Callbacks (`before_agent_callback` & `after_agent_callback`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson: Agent Lifecycle Callbacks (`before_agent_callback` & `after_agent_callback`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In enterprise and production AI agent architectures, you need deterministic observability, audit trails, telemetry, and pre/post-execution hooks that execute regardless of what the LLM generates.

In this lesson, you will learn how to attach **lifecycle callbacks** to Google ADK's `LlmAgent` using **`before_agent_callback`** and **`after_agent_callback`**, and how to inspect and modify session state using **`CallbackContext`**.

---

## 🌟 Architecture & Execution Lifecycle

Lifecycle callbacks wrap the execution of the agent. They fire deterministically before the agent processes a turn and immediately after its response is generated:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as ADK Runner / Web UI
    participant HookPre as before_agent_callback<br/>(on_agent_start)
    participant Agent as LlmAgent (lifecycle_demo_agent)
    participant HookPost as after_agent_callback<br/>(on_agent_end)
    participant State as CallbackContext.state

    User->>Runner: "Explain quantum supremacy in one sentence"
    Runner->>HookPre: Trigger on_agent_start(callback_context)
    HookPre->>State: Store turn_start_time = time.time()
    HookPre-->>Runner: Return None (continue execution)
    Runner->>Agent: Invoke model inference
    Agent-->>Runner: Model response generated
    Runner->>HookPost: Trigger on_agent_end(callback_context)
    HookPost->>State: Calculate duration & record last_run_duration_sec
    HookPost-->>Runner: Return None (complete turn)
    Runner-->>User: Deliver model response
```

---

## 🔑 Key Concepts

### 1. The `CallbackContext` Object
Both callbacks receive an instance of `google.adk.agents.callback_context.CallbackContext`. Key attributes include:
* **`callback_context.agent_name`**: The name of the agent currently running.
* **`callback_context.state`**: The live session state dictionary for reading and writing data across callbacks and turns.

### 2. Pre-Execution Hook (`before_agent_callback`)
Fires before the agent invokes any reasoning or tool logic. Ideal for setting timers, pre-populating user profile data, or checking rate limits:
```python
def on_agent_start(callback_context: CallbackContext):
    print(f"🚀 Agent '{callback_context.agent_name}' starting run.")
    callback_context.state["turn_start_time"] = time.time()
    return None  # Return None to allow normal execution
```

### 3. Post-Execution Hook (`after_agent_callback`)
Fires after the agent completes all reasoning and tool operations. Ideal for calculating turn duration, publishing telemetry to Cloud Monitoring, or logging audit traces:
```python
def on_agent_end(callback_context: CallbackContext):
    start_time = callback_context.state.get("turn_start_time", time.time())
    duration = time.time() - start_time
    print(f"🏁 Agent finished in {duration:.2f}s.")
    callback_context.state["last_run_duration_sec"] = round(duration, 3)
    return None
```

### 4. Flow Control Semantics
* **Returning `None`**: Signals to the ADK execution engine to proceed normally.
* **Returning a value / response object**: Bypasses the model invocation entirely and short-circuits the turn by returning that object directly to the caller.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition configuring `before_agent_callback` and `after_agent_callback` on `root_agent`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone runner verifying timestamp logging and session state persistence in the terminal.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Select **`callbacks_00_lifecycle`**. Enter a prompt and check your terminal console to see the real-time startup and completion logs.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Callbacks & Hooks](https://adk.dev/agents/callbacks/)
* [Lifecycle Interceptors](https://adk.dev/agents/callbacks/#agent-lifecycle)
* [CallbackContext Reference](https://adk.dev/agents/context/)
