"""Module: parallel_agent_00_googlesearch_outputkey / agent.py

Demonstrates concurrent multi-agent fan-out and fan-in synthesis using `ParallelAgent`,
`SequentialAgent`, and session state persistence (`output_key`).

Concepts Covered:
  - DEPRECATION NOTE (ADK 2.0+): `SequentialAgent`, `ParallelAgent`, and `LoopAgent` are `@deprecated` in favor of `Workflow` (see `parallel_agent_01_workflow`). Only use them when nesting directly inside `LlmAgent.sub_agents`.
  - `ParallelAgent`: Executes child agents concurrently via asyncio tasks, drastically reducing total latency.
  - Fan-Out / Fan-In Pattern:
      - Fan-Out: Sub-agents concurrently investigate distinct aspects of a domain.
      - State Storage: Each parallel agent commits findings into a unique `output_key`.
      - Fan-In: A downstream `MergerAgent` executes sequentially after the parallel phase completes,
        synthesizing the combined findings via prompt templating (`{key_a}`, `{key_b}`).
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Financial analysis (parallel stock ticker research), multi-vendor product comparison,
  comprehensive competitive intelligence reports.
"""
import os

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.tools import google_search

# =====================================================================
# 1. Parallel Branch A: Natural Resources Specialist
# =====================================================================
# Runs concurrently with Branch B; writes findings to session.state["natural_resources_countries"]
natural_resource_agent = LlmAgent(
    name="NaturalResourcesAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Researches nations with the largest natural resource reserves.",
    instruction=(
        "You are a geological and natural resource research specialist. "
        "Identify the top countries rich in natural resources relevant to the query. "
        "Summarize the findings concisely in 2-3 lines. Use google_search for grounding."
    ),
    tools=[google_search],
    output_key="natural_resources_countries",
)

# =====================================================================
# 2. Parallel Branch B: GDP Per Capita Specialist
# =====================================================================
# Runs concurrently with Branch A; writes findings to session.state["gdp_growth_countries"]
gdp_percapita_agent = LlmAgent(
    name="GDPPerCapitaResearchAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Researches top economies by GDP per capita.",
    instruction=(
        "You are an economic data specialist. Identify the top 5 countries with the highest "
        "GDP per capita. Summarize the findings concisely in 2-3 lines. Use google_search for grounding."
    ),
    tools=[google_search],
    output_key="gdp_growth_countries",
)

# =====================================================================
# 3. Parallel Fan-Out Block
# =====================================================================
# Orchestrates Branch A and Branch B simultaneously.
parallel_research_block = ParallelAgent(
    name="ParallelResearchAgent",
    description="Executes multiple specialist research agents concurrently.",
    sub_agents=[natural_resource_agent, gdp_percapita_agent],
    # 💡 Learning Note:
    # Sub-agents running inside ParallelAgent should write to distinct output_key names
    # to prevent race conditions or state overwrites.
)

# =====================================================================
# 4. Fan-In Synthesis Agent
# =====================================================================
# Runs after the parallel block finishes; aggregates both state variables into a report.
merger_agent = LlmAgent(
    name="MergerAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Synthesizes findings from parallel research streams into a unified executive brief.",
    instruction="""You are an economic synthesis analyst.
Combine and contrast the research findings gathered by the parallel research agents:

### Raw Findings:
- Natural Resources Data: {natural_resources_countries}
- GDP Per Capita Data: {gdp_growth_countries}

### Required Output:
Synthesize both datasets into a structured brief. Highlight any overlaps between resource wealth
and high GDP per capita, noting economic diversification insights.""",
)

# =====================================================================
# 5. Root Pipeline: Sequential Wrap
# =====================================================================
# Step 1: Run parallel research block -> Step 2: Run merger synthesis
root_agent = SequentialAgent(
    name="ResearchAndSynthesisPipeline",
    description="Executes parallel research followed by aggregated synthesis.",
    sub_agents=[parallel_research_block, merger_agent],
)
