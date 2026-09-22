# Durable Session Persistence with `DatabaseSessionService`


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Durable Session Persistence with `DatabaseSessionService`** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Durable Session Persistence with `DatabaseSessionService`**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Durable Session Persistence with `DatabaseSessionService`**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Scale** — Eliminating memory leaks and single points of failure by externalizing agent state into durable relational databases (SQLite, Cloud SQL PostgreSQL, Cloud Spanner).

---

## 🎯 Architectural Purpose

In production agentic architectures, storing conversational state and history in memory (`InMemorySessionService`) introduces severe operational risks:
1. **Container Restarts & Scale-Down**: Autoscaling event or node recycle deletes active conversational sessions.
2. **Multi-Instance Balancing**: Load balancers routing subsequent turns to different pod replicas cannot locate the conversation state without sticky sessions.
3. **Auditability & Long-Turn Workflows**: Compliance requirements mandate durable, queryable records of every model input, tool invocation, and state mutation.

Google ADK provides `DatabaseSessionService`, an asynchronous SQLAlchemy-powered session management engine supporting SQLite, PostgreSQL, MySQL, Oracle, and Google Cloud Spanner.

---

## 🏗️ Architecture & Lifecycle Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Client
    participant Runner as ADK Runner (Pod A)
    participant Agent as Preferences Agent
    participant DB as SQL Database (SQLite / Cloud SQL)
    participant RunnerB as ADK Runner (Pod B - Cold Start)

    User->>Runner: Turn 1: "Save cloud='Google Cloud' and language='Python'"
    Runner->>DB: get_session(session_id)
    DB-->>Runner: Return Session Record (state={})
    Runner->>Agent: Run Turn with Tool Execution
    Agent->>Runner: save_user_preference("cloud", "Google Cloud")
    Runner->>DB: append_event(state_delta={"pref_cloud": "Google Cloud", ...})
    DB-->>Runner: Commit Transaction
    Runner-->>User: "Preferences saved successfully!"

    Note over Runner, RunnerB: ⚡ Process Boundary / Autoscaler Terminates Pod A ⚡

    User->>RunnerB: Turn 2: "What cloud and language did I configure?"
    RunnerB->>DB: get_session(session_id)
    DB-->>RunnerB: Rehydrated Session (state={'pref_cloud': 'Google Cloud', ...})
    RunnerB->>Agent: Prompt with Rehydrated Session Context
    Agent-->>RunnerB: "You have configured Google Cloud and Python."
    RunnerB-->>User: Verified from Durable Storage
```

---

## 🔍 Core Component Breakdown

| Component | Class | Primary Functionality |
|---|---|---|
| **Durable Service** | `DatabaseSessionService` | Async connection pool managing session tables, message log events, and state dictionaries. |
| **Connection URL** | `db_url="sqlite+aiosqlite:///..."` | Async SQLAlchemy dialect connection string (`postgresql+asyncpg://`, `sqlite+aiosqlite://`). |
| **State Mutation** | `tool_context.session.state[k] = v` | In-memory key-value dictionary persisted via transaction events to SQL. |
| **State Delta Event** | `EventActions(state_delta={...})` | Atomic delta emitted by agents and tools to update session properties. |

---

## 💻 Code Walkthrough

### 1. Declarative Agent (`agent.py`)
Tools access `tool_context.session.state` to inspect or persist values:

```python
from google.adk.agents import Agent
from google.adk.tools import ToolContext


def save_user_preference(key: str, value: str, tool_context: ToolContext) -> str:
    pref_key = f"pref_{key.strip().lower()}"
    tool_context.session.state[pref_key] = value.strip()
    return f"Saved '{key}' = '{value}' in durable state."


root_agent = Agent(
    name="durable_preferences_agent",
    model="gemini-2.5-flash",
    instruction="Assist with managing durable user preferences.",
    tools=[save_user_preference],
)
```

### 2. Standalone Verification Runner (`agent_noweb.py`)
Demonstrates true process boundary simulation:
1. Connects `db_service_a` and creates session `session_id`.
2. Emits state changes.
3. Explicitly garbage-collects `runner_a` and `db_service_a`.
4. Connects a fresh `db_service_b` instance and reloads the session by ID, proving durability.

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable verification (Process restart simulation)
uv run python agent_noweb.py

# Option B: Run in ADK Web UI
adk web
```

---

## 🔗 Official Documentation Links

- [Google ADK Database Sessions Guide](https://adk.dev/sessions/database/)
- [SQLAlchemy Async Engine Documentation](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [Google Cloud SQL for PostgreSQL Integration](https://cloud.google.com/sql/docs/postgres)
