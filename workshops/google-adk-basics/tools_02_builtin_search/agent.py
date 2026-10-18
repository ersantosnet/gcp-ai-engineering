"""Module: tools_02_builtin_search / agent.py

Demonstrates built-in Google Search Grounding in ADK using the pre-packaged `google_search` tool.

Concepts Covered:
  - First-Party Search Grounding: Zero custom scraping or API integration needed.
  - Grounding Metadata: Gemini attaches search queries, source snippets, and citation links.
  - Hallucination Mitigation: Grounds responses in real-time public web facts.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Fact-checking, breaking news summaries, market research, competitor intelligence,
  and up-to-date documentation lookups beyond the model's knowledge cutoff.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import google_search


# =====================================================================
# 1. Search-Grounded Agent Definition
# =====================================================================
# Attaching `google_search` injects the native Google Search tool declaration
# into the Gemini API request, activating real-time web retrieval.
root_agent = LlmAgent(
    name="search_grounded_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A research agent grounded with live, real-time Google Search results.",
    instruction=(
        "You are an expert research assistant. Ground all your answers with up-to-date facts "
        "using the `google_search` tool. Provide concise answers and cite relevant sources."
    ),
    tools=[google_search],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - generate_content_config: Lowering temperature (e.g. 0.0 to 0.2) helps maximize grounding fidelity.
    # - output_key: Store research findings into session state for downstream synthesis agents.
    # - sub_agents: You can compose this search specialist inside a team of analysts.
)
