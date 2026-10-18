"""Module: parallel_agent_01_workflow / agent.py

Demonstrates modern ADK 2.0+ concurrent fan-out and barrier synchronization
using `Workflow(edges=[("START", [r1, r2, r3]), ([r1, r2, r3], JoinNode(...)), ...])`.

Concepts Covered:
  - ADK 2.0 `Workflow` Fan-Out: Replacing `@deprecated` `ParallelAgent` with graph edges `("START", [a, b, c])`.
  - `JoinNode` Barrier Synchronization: Waits until all predecessor branches complete and collects their outputs into a dict `{node_name: output}`.
  - Map-Style Parallel Worker Pattern: Configurable concurrency (`max_concurrency` on `Workflow`, or `Edge(..., parallel_worker=True)` in ADK 2.12+).
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).
"""

import os

from google.adk.agents import LlmAgent
from google.adk.tools import google_search
from google.adk.workflow import JoinNode, Workflow

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# 1. Three Parallel Specialist Researchers
renewable_energy_researcher = LlmAgent(
    name="RenewableEnergyResearcher",
    model=MODEL_ID,
    description="Researches solar, wind, and grid-scale battery storage breakthroughs.",
    instruction=(
        "Research the latest breakthroughs in renewable energy and grid-scale storage. "
        "Summarize findings in 1-2 concise sentences."
    ),
    tools=[google_search],
    output_key="renewable_energy_result",
)

electric_vehicle_researcher = LlmAgent(
    name="ElectricVehicleResearcher",
    model=MODEL_ID,
    description="Researches solid-state EV batteries and charging infrastructure.",
    instruction=(
        "Research the latest developments in electric vehicle (EV) solid-state batteries. "
        "Summarize findings in 1-2 concise sentences."
    ),
    tools=[google_search],
    output_key="ev_technology_result",
)

carbon_capture_researcher = LlmAgent(
    name="CarbonCaptureResearcher",
    model=MODEL_ID,
    description="Researches direct air capture (DAC) and industrial decarbonization.",
    instruction=(
        "Research the current viability and scaling of direct air carbon capture (DAC). "
        "Summarize findings in 1-2 concise sentences."
    ),
    tools=[google_search],
    output_key="carbon_capture_result",
)

# 2. Barrier Synchronization Node (JoinNode)
join_research = JoinNode(
    name="join_research_branches",
    description="Waits for all 3 parallel research branches to complete and merges their outputs.",
)

# 3. Fan-In Synthesis Agent
synthesis_agent = LlmAgent(
    name="CleanTechSynthesizer",
    model=MODEL_ID,
    description="Synthesizes parallel research outputs into a structured executive briefing.",
    instruction=(
        "You are the Lead Sustainability Editor. Synthesize the 3 parallel research reports below "
        "into a structured executive briefing with sections for Renewable Energy, EV Technology, and Carbon Capture:\n\n"
        "- Renewable Energy: {renewable_energy_result}\n"
        "- EV Technology: {ev_technology_result}\n"
        "- Carbon Capture: {carbon_capture_result}"
    ),
)

# 4. Graph Workflow Definition (Replaces ParallelAgent + SequentialAgent)
root_agent = Workflow(
    name="parallel_research_workflow",
    max_concurrency=3,
    edges=[
        (
            "START",
            [
                renewable_energy_researcher,
                electric_vehicle_researcher,
                carbon_capture_researcher,
            ],
        ),
        (
            [
                renewable_energy_researcher,
                electric_vehicle_researcher,
                carbon_capture_researcher,
            ],
            join_research,
        ),
        (join_research, synthesis_agent),
    ],
)
