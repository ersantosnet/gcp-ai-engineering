"""Module: sequential_agent_00 / agent.py

Demonstrates linear multi-agent workflow pipelines using `SequentialAgent` and
inter-agent data handoff via `output_key` and session state templating (`{key}`).

Concepts Covered:
  - DEPRECATION NOTE (ADK 2.0+): `SequentialAgent`, `ParallelAgent`, and `LoopAgent` are `@deprecated` in favor of `Workflow` (see `sequential_agent_00_workflow`). Only use them when nesting directly inside `LlmAgent.sub_agents`.
  - `SequentialAgent`: Executes child sub-agents in deterministic, serial order.
  - State Handoff Pipeline:
      1. Agent 1 computes a value and saves it into `session.state` via `output_key`.
      2. Agent 2 dynamically consumes that value via `{variable_name}` prompt templating.
  - Deterministic vs. Probabilistic Orchestration:
      - `LlmAgent(sub_agents=...)`: Model decides when/if to route.
      - `SequentialAgent(sub_agents=...)`: Guarantees 100% predictable execution order.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Data enrichment pipelines (e.g., Extract Entity -> Lookup Enrichment Data -> Format Final Report).
"""
import os

from google.adk.agents import LlmAgent, SequentialAgent

# =====================================================================
# 1. Step 1: Capital Discovery Agent
# =====================================================================
# output_key automatically writes the text response into session.state["capital_city"]
capital_agent = LlmAgent(
    name="capital_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Identifies the capital city of a given country.",
    instruction=(
        "You are an agent that identifies the capital city of a country. "
        "Return strictly the capital city name, nothing else."
    ),
    output_key="capital_city",
    # 💡 Learning Note:
    # When output_key is set, the entire response (or output_schema object)
    # is committed to session.state upon step completion.
)

# =====================================================================
# 2. Step 2: Demographics Agent
# =====================================================================
# Reads {capital_city} directly from session.state via prompt templating
population_agent = LlmAgent(
    name="population_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Provides demographic information for a capital city.",
    instruction=(
        "You are a demographic analyst. Given the capital city: {capital_city}, "
        "provide the approximate population and a brief one-sentence interesting demographic fact."
    ),
)

# =====================================================================
# 3. Root Pipeline: SequentialAgent Orchestrator
# =====================================================================
# Runs capital_agent first, commits output_key, then runs population_agent.
root_agent = SequentialAgent(
    name="pipeline_agent",
    sub_agents=[capital_agent, population_agent],  # Strictly ordered execution list
    # 💡 Learning Note: Other Useful Options
    # - sub_agents: Can contain any Agent type (LlmAgent, ParallelAgent, or nested SequentialAgent).
)
