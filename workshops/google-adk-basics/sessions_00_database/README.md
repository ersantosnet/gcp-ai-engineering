# 💾 Lesson 10: Persistent Database Sessions (SQLite & DatabaseSessionService)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **💾 Lesson 10: Persistent Database Sessions (SQLite & DatabaseSessionService)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **💾 Lesson 10: Persistent Database Sessions (SQLite & DatabaseSessionService)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **💾 Lesson 10: Persistent Database Sessions (SQLite & DatabaseSessionService)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In previous lessons, conversation history lived in RAM via `InMemorySessionService`, vanishing when the Python process stopped. In this lesson, you will persist conversation turns and state to disk using **`DatabaseSessionService`**.

---

## 🌟 Concept & Motivation

In production systems, users expect their conversation history to survive server restarts, pod deployments, and browser refreshes.

- **`DatabaseSessionService`**: A production-ready session service backed by SQLAlchemy.
- Supports local SQLite (`sqlite+aiosqlite:///sessions.db`) for development and Cloud SQL / PostgreSQL for enterprise production clusters.
- All conversation turns, function call events, and state mutations are durably committed as relational rows in SQLite.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart TD
    subgraph RUNTIME_1["Process 1: Initial Conversation"]
        RUNNER_1["Runner"] --> DB_SVC_1["DatabaseSessionService"]
        USER_1["User Turn 1: 'My secret code is ALPHA-42'"] --> RUNNER_1
    end

    subgraph STORAGE["Durable Disk Storage"]
        SQLITE[("SQLite Database: sessions.db")]
        TABLES["Tables: sessions, events, state"]
    end

    subgraph RESTART["Process Restart"]
        KILL["Process Terminated / Server Restarts"]
    end

    subgraph RUNTIME_2["Process 2: Resumed Session"]
        RUNNER_2["Runner"] --> DB_SVC_2["DatabaseSessionService"]
        USER_2["User Turn 2: 'What is my secret code?'"] --> RUNNER_2
    end

    DB_SVC_1 -->|"Commits Events & State"| SQLITE
    RUNTIME_1 -.-> KILL
    KILL -.-> RUNTIME_2
    SQLITE -->|"Rehydrates History"| DB_SVC_2
    RUNNER_2 -->|"Answers: 'ALPHA-42'"| USER_2
```

---

## 🔍 Code Walkthrough

### 1. Agent Definition (`agent.py`)
```python
from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="persistent_support_agent",
    model="gemini-3.8-flash",
    description="A support assistant that maintains conversational context across server restarts.",
    instruction="You are a helpful persistent assistant. Remember facts the user shares across sessions.",
)
```

### 2. Database Session Initialization (`agent_noweb.py`)
```python
from google.adk.sessions import DatabaseSessionService

DB_URI = "sqlite+aiosqlite:///sessions.db"

# 1. Initialize persistent SQLite database session service
db_service = DatabaseSessionService(db_uri=DB_URI)

# 2. Re-open or create persistent session
session = await db_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)
if not session:
    session = await db_service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)

# 3. Bind to runner
runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=db_service)
```

---

## 🚀 How to Run

### Standalone Terminal Runner
Run `agent_noweb.py` twice!
```bash
uv run python agent_noweb.py
```
1. On the first run, the agent records your secret code to `sessions.db`.
2. Notice the newly generated `sessions.db` file in the folder.
3. On the second run (or subsequent queries), the agent reads directly from SQLite and recalls your secret code!

---

## 💡 Key Takeaways & Best Practices
- Always use the asynchronous driver syntax for SQLite: `sqlite+aiosqlite:///path/to/db.sqlite`.
- In production, swap the SQLite connection string for Cloud SQL / PostgreSQL without changing any application code.
- Ensure `DatabaseSessionService` migrations run during deployment.

---

## 📚 Official Documentation Links
- [Google ADK Database Sessions Guide](https://adk.dev/sessions/)
- [SQLAlchemy 2.0 Async Reference](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)

> [!IMPORTANT]
> **`DatabaseSessionService` Best Practices & Schema Migration (ADK 2.x):**
> - Always check `await session_service.get_session(...)` before calling `await session_service.create_session(...)` when resuming existing conversations so prior turns are preserved.
> - When upgrading `google-adk` across minor/major versions with an existing SQLite/PostgreSQL database, run `adk migrate session --db_url <DB_URL>` to apply schema migrations cleanly.
