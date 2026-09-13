# 🗄️ Lesson: Persistent Database Sessions (SQLite)

In previous lessons, you used `InMemorySessionService`, which keeps conversation history and state in volatile RAM. If your application restarts, crashes, or scales to zero (e.g. on Cloud Run), all memory is lost.

In this lesson, you will learn how to use **`DatabaseSessionService`** to durably persist sessions in an SQL database like SQLite, PostgreSQL, or Cloud SQL.

---

## 🌟 Key Concept

ADK provides `DatabaseSessionService` to store turns, events, and session state directly in a relational database.

### Async Driver Requirement
`DatabaseSessionService` requires an **async database driver**:
* For SQLite: Use `sqlite+aiosqlite:///path/to/db.sqlite`
* For PostgreSQL: Use `postgresql+asyncpg://user:pass@host/dbname`

```python
from google.adk.sessions import DatabaseSessionService

# Point to local SQLite file with async driver
session_service = DatabaseSessionService(
    db_url="sqlite+aiosqlite:///./sessions.db"
)
```

Whenever the runner executes turns, it automatically records messages, model responses, and state deltas to the database. When the user returns later (even after server restarts), the session history is seamlessly restored.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `sessions_00_database`.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
This script executes two turns simulating an application restart between them. It verifies that the agent correctly recalls facts stored during the first turn from the `sessions.db` file.
