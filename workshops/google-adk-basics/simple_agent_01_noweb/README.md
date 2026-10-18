# ⚡ Lesson 01: Bringing Agents to Life (Runners & Multi-Turn Memory)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **⚡ Lesson 01: Bringing Agents to Life (Runners & Multi-Turn Memory)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **⚡ Lesson 01: Bringing Agents to Life (Runners & Multi-Turn Memory)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **⚡ Lesson 01: Bringing Agents to Life (Runners & Multi-Turn Memory)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In Lesson 00, you defined an agent blueprint. In this lesson, you will master the **ADK Execution Lifecycle**: how the **`Runner`** and **`InMemorySessionService`** coordinate multi-turn conversational memory.

---

## 🌟 Concept & Motivation

A raw LLM API call is stateless: it has no memory of what happened in the previous request. 

To create conversational agents, ADK introduces two core runtime components:
1. **`SessionService`**: Manages the chronological event stream (`Event`), session metadata (`user_id`, `session_id`, `app_name`), and conversational state.
2. **`Runner`**: The central orchestrator that takes a user query, fetches past session history from the `SessionService`, sends the unified context to the LLM, collects output events, and commits the new turns back to storage.

This lesson proves how multi-turn state preservation works offline without any web server or UI.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User / Script
    participant Runner as ADK Runner
    participant Session as InMemorySessionService
    participant Agent as root_agent (LlmAgent)
    participant Gemini as Google Gemini 2.5 Flash

    User->>Session: create_session(app_name, user_id, session_id)
    Note over Session: Session initialized in RAM
    
    rect rgb(240, 248, 255)
        Note over User, Gemini: Turn 1: "My name is Alice"
        User->>Runner: run_async(user_id, session_id, message="My name is Alice")
        Runner->>Session: Fetch session history (empty)
        Runner->>Agent: Invoke agent logic
        Agent->>Gemini: Prompt: "My name is Alice"
        Gemini-->>Agent: "Nice to meet you, Alice!"
        Agent-->>Runner: Yield ResponseEvent
        Runner->>Session: Commit User & Assistant Events
        Runner-->>User: "Nice to meet you, Alice!"
    end

    rect rgb(255, 250, 240)
        Note over User, Gemini: Turn 2: "Do you remember my name?"
        User->>Runner: run_async(user_id, session_id, message="Do you remember my name?")
        Runner->>Session: Fetch session history (Includes Turn 1)
        Runner->>Agent: Forward full chronological history
        Agent->>Gemini: Sends complete conversation context
        Gemini-->>Agent: "Yes, your name is Alice!"
        Agent-->>Runner: Yield ResponseEvent
        Runner->>Session: Commit Turn 2 Events
        Runner-->>User: "Yes, your name is Alice!"
    end
```

---

## 🔍 Code Walkthrough

### 1. Declarative Agent Definition (`agent.py`)
```python
from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="simple_agent_01",
    model="gemini-3.8-flash",
    description="A simple agent demonstrating in-memory session execution.",
    instruction="You are a helpful and concise assistant.",
)
```

### 2. Multi-Turn Execution (`agent_noweb.py`)
```python
# Initialize in-memory session service
session_service = InMemorySessionService()
await session_service.create_session(
    app_name=APP_NAME,
    user_id=USER_ID,
    session_id=SESSION_ID,
)

# Bind the agent and session service inside Runner
runner = Runner(
    app_name=APP_NAME,
    agent=root_agent,
    session_service=session_service,
)

# Execute Turn 1
await ask_agent(runner, "Hello! My name is Alice.")

# Execute Turn 2 - The agent retains context from Turn 1!
await ask_agent(runner, "Do you remember my name?")
```
- Because both queries share the exact same `session_id`, the `InMemorySessionService` passes the full conversation transcript back to Gemini.
- The agent effortlessly answers: *"Yes, your name is Alice!"*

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

Expected output:
```text
=== Multi-Turn Offline Session Demo ===

User: Hello! My name is Alice.
Agent: Hello Alice! How can I help you today?

User: What is the square root of 144?
Agent: The square root of 144 is 12.

User: Do you remember my name?
Agent: Yes, your name is Alice!
```

---

## 💡 Key Takeaways & Best Practices
- Agents themselves are stateless blueprints; conversations and memory belong to the **`Session`**.
- The `Runner` abstracts away token packing, history maintenance, and streaming.
- `InMemorySessionService` is ideal for unit tests, rapid scripting, and CI/CD pipelines.

---

## 📚 Official Documentation Links
- [Google ADK Runners Documentation](https://adk.dev/events/)
- [Google ADK Sessions Overview](https://adk.dev/sessions/)
- [Gemini Multi-Turn Chat Concepts](https://ai.google.dev/gemini-api/docs/text-generation#chat)
