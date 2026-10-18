"""Module: memory_00_long_term_memory / agent.py

Demonstrates cross-session episodic and semantic memory using ADK's `MemoryService`
and the built-in `load_memory` retrieval tool.

Concepts Covered:
  - Session State vs. Memory Bank:
      - `SessionState`: Confined to a single `(session_id)`.
      - `MemoryService` (Memory Bank): Cross-session vector store indexing past user interactions
        across days, weeks, or distinct application instances.
  - `load_memory`: Pre-built ADK tool that queries the memory bank using semantic similarity.
  - Pluggable Storage Backends:
      - `InMemoryMemoryService`: Local testing and experimentation.
      - `VertexAiMemoryBankService`: Production-grade vector store managed by Google Cloud.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Enterprise architecture companions remembering historical Architecture Decision Records (ADRs),
  longitudinal healthcare advisors, cross-ticket IT support assistants.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import load_memory

# =====================================================================
# 1. Memory Architect Agent Definition
# =====================================================================
# Equipping `load_memory` enables the model to perform semantic similarity queries
# against the runner's configured MemoryService.
root_agent = LlmAgent(
    name="memory_architect_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An AI enterprise architect assistant with access to persistent cross-session memory.",
    instruction=(
        "You are an enterprise AI architect. You have access to a long-term Memory Bank. "
        "Whenever the user asks about prior discussions, past decisions, or previous architectural reviews, "
        "always invoke the `load_memory` tool to search and retrieve relevant past context. "
        "Ground your answers strictly in the retrieved memory records."
    ),
    tools=[load_memory],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - memory_service: Bound at the Runner/Server level (e.g. VertexAiMemoryBankService).
    # - generate_content_config: Low temperature (e.g. 0.0) ensures high-precision memory recall.
)
