"""Module: artifacts_00_session_artifacts / agent.py

Demonstrates managing file attachments and documents using ADK Session Artifacts
and the `load_artifacts` dynamic retrieval tool.

Concepts Covered:
  - Session Artifacts: Large or binary objects (PDFs, contracts, images, logs) scoped to a session.
  - State vs. Artifacts:
      - `session.state`: Lightweight key-value metadata evaluated on every turn.
      - `artifact_service`: Out-of-band document store; documents are fetched only on demand.
  - `load_artifacts`: Built-in tool allowing the agent to inspect filenames and dynamically
    load contents into context without consuming prompt tokens on turns that don't need it.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Document analysis, contract review, invoice processing, PDF Q&A, log analysis,
  and large dataset exploration without context window exhaustion.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import load_artifacts


# =====================================================================
# 1. Artifact Reader Agent Definition
# =====================================================================
# Attaching `load_artifacts` equips the model with a tool to read files stored
# in the session's ArtifactService (e.g., InMemoryArtifactService or GcsArtifactService).
root_agent = LlmAgent(
    name="artifact_reader_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that inspects and answers questions about session artifacts and uploaded documents.",
    instruction=(
        "You are an analytical document assistant with access to session artifacts. "
        "When the user asks questions about documents or files, ALWAYS use the `load_artifacts` "
        "tool to inspect the relevant artifact and base your response strictly on its exact contents."
    ),
    tools=[load_artifacts],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - artifact_service: Configured on the Runner / Web UI server (e.g. GcsArtifactService for cloud storage).
    # - generate_content_config: Low temperature (e.g. 0.1) ensures high fidelity to contract terms.
    # - output_key: Store extracted clauses or summaries into session state.
)
