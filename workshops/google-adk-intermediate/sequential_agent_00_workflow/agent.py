"""Module: sequential_agent_00_workflow / agent.py

Demonstrates graph-based workflow pipelines using ADK's `Workflow` class
with directed edges: `("START", agent_1, agent_2)`.

Concepts Covered:
  - Graph-Based Orchestration: Defining execution paths with explicit directed edges.
  - `Workflow`: A general graph engine supporting linear, branching, or cyclical execution topologies.
  - Special Entry Node `"START"`: Indicates where execution commences when a user query arrives.
  - State passing in Workflows: `create_essay_agent` emits `output_key="essay_output"`,
    which `review_essay_agent` consumes via `{essay_output}` prompt templating.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Content production and editorial review pipelines (e.g., Draft Writer -> Editor -> Legal Compliance).
"""
import os

from google.adk.agents import LlmAgent
from google.adk.workflow import Workflow

# =====================================================================
# 1. First Stage Node: Essay Creator
# =====================================================================
create_essay_agent = LlmAgent(
    name="create_essay_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Drafts a concise essay on a specified topic.",
    instruction="Write a concise 2-paragraph essay about the topic given by the user.",
    output_key="essay_output",
)

# =====================================================================
# 2. Second Stage Node: Essay Reviewer & Critic
# =====================================================================
review_essay_agent = LlmAgent(
    name="review_essay_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Critiques and provides quality feedback on the drafted essay.",
    instruction=(
        "Review the drafted essay below:\n"
        "'''\n"
        "{essay_output}\n"
        "'''\n"
        "Provide 3 bullet points of constructive critique and assign a quality score from 1-10."
    ),
)

# =====================================================================
# 3. Graph Workflow Definition
# =====================================================================
# Edges define graph connectivity.
# ("START", create_essay_agent, review_essay_agent) routes execution from
# the entry node START through create_essay_agent, and directly onward to review_essay_agent.
root_agent = Workflow(
    name="essay_pipeline_workflow",
    edges=[("START", create_essay_agent, review_essay_agent)],
    # 💡 Learning Note: Other Useful Options
    # - edges can also express forks: [("START", classifier), (classifier, agent_a), (classifier, agent_b)]
    # - Conditional routing conditions can be applied to edges.
)