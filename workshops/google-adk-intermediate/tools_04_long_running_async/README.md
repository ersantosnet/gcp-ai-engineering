# ⏳ Lesson 12: Asynchronous Long-Running Operations (LongRunningFunctionTool)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 12: Asynchronous Long-Running Operations (LongRunningFunctionTool)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 12: Asynchronous Long-Running Operations (LongRunningFunctionTool)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 12: Asynchronous Long-Running Operations (LongRunningFunctionTool)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Standard function tools are synchronous and blocking: the agent must wait for the function to return before continuing. However, real-world tasks like cloud cluster deployments, large-scale ETL jobs, or background data migrations can take minutes or hours. In this lesson, you will master **`LongRunningFunctionTool`**.

---

## 🌟 Concept & Motivation

In ADK, **`LongRunningFunctionTool`** flags a tool as an asynchronous interrupt:
1. **Initiation**: The agent calls the tool. The tool triggers the external background worker and returns an initial tracking payload (`job_id`, `status: QUEUED`).
2. **Turn Suspension**: The ADK Runner yields an `Event` containing `long_running_tool_ids` and pauses turn execution, releasing computational resources.
3. **Resumption**: When the background worker finishes, an external webhook or runner invocation supplies the `FunctionResponse` matching the `function_call_id`, allowing the agent to resume seamlessly.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Runner as ADK Runner
    participant Agent as root_agent (LlmAgent)
    participant Tool as LongRunningFunctionTool
    participant Background as Cloud Migration Worker

    User->>Runner: "Migrate database 'analytics_dw'"
    Runner->>Agent: Process query
    Agent->>Tool: Calls start_database_migration('analytics_dw')
    Tool->>Background: Enqueues migration job
    Tool-->>Agent: Returns tracking payload {job_id: "MIGRATE-9921", status: "QUEUED"}
    Agent-->>Runner: Yields Event with long_running_tool_ids
    Note over Runner: Runner PAUSES turn execution!
    Runner-->>User: "Migration enqueued. Tracking ticket: MIGRATE-9921."
    
    Note over Background: ... Migration completes asynchronously in background ...
```

---

## 🔍 Code Walkthrough

### 1. Declaring a Long-Running Tool (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.adk.tools import LongRunningFunctionTool, ToolContext

def start_database_migration(database_name: str, tool_context: ToolContext) -> dict:
    """Initiates an asynchronous data warehouse migration job."""
    return {
        "job_id": "MIGRATE-9921",
        "database": database_name,
        "status": "QUEUED_IN_BACKGROUND",
    }

# Wrap function in LongRunningFunctionTool
migration_tool = LongRunningFunctionTool(func=start_database_migration)

root_agent = LlmAgent(
    name="migration_orchestrator_agent",
    model="gemini-2.5-flash",
    description="An agent that coordinates asynchronous long-running database migration jobs.",
    instruction="When asked to migrate data, use start_database_migration.",
    tools=[migration_tool],
)
```

### 2. Observing Turn Pause in the Runner (`agent_noweb.py`)
```python
async for event in responses:
    if getattr(event, "long_running_tool_ids", None):
        print(f"⏸️ [PAUSED] Execution paused for: {event.long_running_tool_ids}")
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
User Query: Please migrate the 'analytics_dw' database to BigQuery.

⏸️ [PAUSED] Execution paused for asynchronous long-running tool(s): {'...'}
Agent Final Output:
I have initiated the migration for the 'analytics_dw' database. 
Your tracking ticket is MIGRATE-9921 and the job is queued in the background.
```

---

## 💡 Key Takeaways & Best Practices
- Use `LongRunningFunctionTool` for any operation that exceeds typical interactive request timeouts (e.g., > 10 seconds).
- The returned event contains `long_running_tool_ids`, which client frontends can use to display progress spinners or poll background status.
- Resuming a paused session is done by passing the `function_response` for that specific call ID.

---

## 📚 Official Documentation Links
- [Google ADK Long-Running Tools Guide](https://adk.dev/tools-custom/long-running/)
- [Gemini Function Calling Lifecycle](https://ai.google.dev/gemini-api/docs/function-calling)
