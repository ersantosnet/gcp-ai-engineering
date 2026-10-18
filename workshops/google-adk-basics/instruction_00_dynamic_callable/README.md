# 🎭 Lesson 16: Dynamic Instructions (Context-Aware Callables)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🎭 Lesson 16: Dynamic Instructions (Context-Aware Callables)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🎭 Lesson 16: Dynamic Instructions (Context-Aware Callables)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🎭 Lesson 16: Dynamic Instructions (Context-Aware Callables)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Static string instructions cannot react to changing operational conditions, current timestamps, or evolving user roles. In this lesson, you will master **Dynamic Callable Instructions** in Google ADK.

---

## 🌟 Concept & Motivation

In ADK, an agent's `instruction` parameter can be a static string OR an asynchronous/synchronous Python function:
```python
Callable[[ReadonlyContext], str | Awaitable[str]]
```
- On **every single conversation turn**, ADK evaluates this function just before constructing the model payload.
- The function receives a **`ReadonlyContext`** object providing access to `context.state`, session identifiers, and user metadata.
- Allows injecting live UTC timestamps, checking database permissions, or altering agent persona conditionally without mutating prompt templates.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User Turn
    participant Runner as ADK Runner
    participant Agent as root_agent
    participant Fn as dynamic_instruction_provider
    participant Gemini as Gemini 2.5 Flash

    User->>Runner: "What is my account status?"
    Runner->>Agent: Initiate turn
    Agent->>Fn: Call dynamic_instruction_provider(context)
    Note over Fn: Inspects context.state['user_tier'] & live UTC time
    Fn-->>Agent: Returns: "Current UTC: 2026-09-13. User Tier: VIP Platinum..."
    Agent->>Gemini: Sends freshly computed system instruction + Query
    Gemini-->>Agent: "Welcome VIP Platinum member! As of September 13th..."
    Agent-->>User: Final Response
```

---

## 🔍 Code Walkthrough

### 1. The Dynamic Instruction Callable (`agent.py`)
```python
from datetime import datetime, timezone
from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext

def dynamic_instruction_provider(context: ReadonlyContext) -> str:
    """Computes dynamic system instructions on every turn based on runtime context."""
    current_time_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    user_tier = context.state.get("user_tier", "Standard")
    
    return (
        f"You are a helpful customer concierge assistant.\n"
        f"Current system timestamp: {current_time_utc}.\n"
        f"User Service Tier: {user_tier}.\n"
        f"Always greet the user by acknowledging their service tier ({user_tier}) and state the current UTC time."
    )

root_agent = LlmAgent(
    name="dynamic_instruction_agent",
    model="gemini-3.8-flash",
    description="An agent whose system instructions are dynamically generated at runtime via a Python callable.",
    instruction=dynamic_instruction_provider,
)
```

### 2. Standalone Verification (`agent_noweb.py`)
```python
# Create session with VIP status in state
await session_service.create_session(
    app_name=APP_NAME,
    user_id=USER_ID,
    session_id=SESSION_ID,
    state={"user_tier": "VIP Platinum"},
)

content = types.Content(role="user", parts=[types.Part.from_text(text="Hi! Can you give me an update on my account status?")])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

Expected Output:
```text
Agent Response:
Hello! As a VIP Platinum member, I'm delighted to assist you today. 
The current time is 2026-09-13 00:30:00 UTC. Your account is in excellent standing...
```

---

## 💡 Key Takeaways & Best Practices
- Prefer dynamic callable instructions over string concatenation; it keeps your agent definition clean and modular.
- `ReadonlyContext` is read-only, preventing accidental race conditions or side-effects during prompt preparation.
- You can make the callable `async def` if you need to fetch real-time data from an external cache or database!

---

## 📚 Official Documentation Links
- [Google ADK Dynamic Instructions Guide](https://adk.dev/agents/)
- [Context and State in ADK](https://adk.dev/sessions/state/)
