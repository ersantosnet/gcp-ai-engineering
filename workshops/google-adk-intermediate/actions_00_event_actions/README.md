# 🕹️ Lesson 11: Direct Control Flow via EventActions (skip_summarization & escalate)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🕹️ Lesson 11: Direct Control Flow via EventActions (skip_summarization & escalate)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🕹️ Lesson 11: Direct Control Flow via EventActions (skip_summarization & escalate)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🕹️ Lesson 11: Direct Control Flow via EventActions (skip_summarization & escalate)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In standard agent execution, when a tool returns data, the agent automatically triggers an extra LLM call to summarize the output in natural language. But what if you want raw JSON for an API response, or need to forcefully break out of an agent loop? In this lesson, you will master **`tool_context.actions` (`EventActions`)**.

---

## 🌟 Concept & Motivation

The **`tool_context.actions`** object allows custom Python tools to directly signal the ADK event loop:
1. **`skip_summarization = True`**:
   - Instructs the runner to bypass the final LLM summarization step.
   - The tool's return dictionary is emitted directly as the final turn output!
   - Saves significant tokens and cuts response latency in half.
2. **`escalate = True`**:
   - Programmatically breaks out of a `LoopAgent` or signals execution escalation up to a parent coordinator.
   - Eliminates fragile "prompt-based" exit phrases like *"if the design is good, write 'The design is good'"*.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Client as User / API Client
    participant Runner as ADK Runner
    participant Agent as root_agent (LlmAgent)
    participant Tool as get_raw_telemetry (Python Tool)

    Client->>Runner: "Give me telemetry for PROD-US-EAST"
    Runner->>Agent: Prompt
    Agent->>Tool: Calls get_raw_telemetry(cluster_id="PROD-US-EAST")
    Note over Tool: Sets tool_context.actions.skip_summarization = True
    Tool-->>Agent: Returns raw dict: {active_nodes: 64, cpu_load: 28.4%...}
    Note over Agent, Runner: Runner detects skip_summarization! Bypasses second LLM call!
    Runner-->>Client: Returns raw dictionary immediately
```

---

## 🔍 Code Walkthrough

### 1. Manipulating Actions Inside Tools (`agent.py`)
```python
from google.adk.tools import ToolContext

def get_raw_telemetry(cluster_id: str, tool_context: ToolContext) -> dict:
    """Returns raw machine-readable telemetry without LLM rewording."""
    # Instruct ADK to bypass the summarizer LLM turn
    tool_context.actions.skip_summarization = True
    return {
        "cluster_id": cluster_id,
        "active_nodes": 64,
        "cpu_load_pct": 28.4,
        "health_status": "OPTIMAL",
    }

def trigger_emergency_escalation(incident_summary: str, tool_context: ToolContext) -> dict:
    """Escalates an unresolvable incident to human on-call engineers."""
    # Programmatic signal to break loops or escalate up hierarchy
    tool_context.actions.escalate = True
    return {"status": "ESCALATED", "ticket": "INCIDENT-991"}
```

### 2. Standalone Verification (`agent_noweb.py`)
```python
await run_query(runner, "Give me the telemetry for cluster PROD-US-EAST.")
# Notice that the output is instantaneous and preserves the exact tool payload!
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

---

## 💡 Key Takeaways & Best Practices
- Use `skip_summarization=True` whenever your agent serves an API endpoint that expects pure JSON without conversational fluff.
- Use `escalate=True` for algorithmic exit criteria in loops and state machines.
- `tool_context.actions` also supports `state_delta` for atomic multi-key state commits.

---

## 📚 Official Documentation Links
- [Google ADK Context & Actions Reference](https://adk.dev/context/)
- [Multi-Agent Routing & Escalation](https://adk.dev/agents/routing/)
