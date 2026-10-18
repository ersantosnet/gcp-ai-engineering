"""Module: sessions_00_database / agent.py

Demonstrates enterprise session persistence using `DatabaseSessionService` backed
by SQLite (or PostgreSQL/Cloud SQL) via SQLAlchemy async drivers.

Concepts Covered:
  - Volatile vs Persistent Sessions: Why production systems require external session stores.
  - `DatabaseSessionService`: Seamless persistence for conversation events, messages, and state.
  - Surviving Process Restarts: Cold starts, container scaling, and service restarts without data loss.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Customer support portals, long-running research tasks, multi-day user engagements,
  and containerized microservices deployed on Cloud Run or Kubernetes where instances
  scale to zero.
"""
import os

from google.adk.agents import LlmAgent

# =====================================================================
# 1. Persistent Companion Agent Definition
# =====================================================================
# The agent itself remains decoupled from the persistence backend.
# The session storage strategy (InMemory vs DatabaseSessionService) is chosen
# at the Runner / Server level, ensuring total architectural portability.
root_agent = LlmAgent(
    name="persistent_companion_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A helpful assistant that remembers details across persistent sessions.",
    instruction=(
        "You are a helpful companion assistant. "
        "Pay close attention to personal details the user shares (such as their name, "
        "job role, preferences, or active projects). Reference these details naturally "
        "when answering subsequent questions."
    ),
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - tools: Attach functions or MCP tools to enrich interactions.
    # - output_key: Automatically persist structured outputs into session state stored in the database.
    # - generate_content_config: Control temperature and generation parameters.
)
