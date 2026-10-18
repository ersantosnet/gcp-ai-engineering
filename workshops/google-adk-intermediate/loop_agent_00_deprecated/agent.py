"""Module: loop_agent_00_deprecated / agent.py

Demonstrates iterative refinement loops using ADK's legacy `LoopAgent`.

Concepts Covered:
  - DEPRECATION NOTE (ADK 2.0+): `SequentialAgent`, `ParallelAgent`, and `LoopAgent` are `@deprecated` in favor of `Workflow` (see `loop_agent_01_workflow`). Only use them when nesting directly inside `LlmAgent.sub_agents`.
  - Iterative Refinement: Generating an initial artifact, critiquing it, and refining in cycles.
  - `LoopAgent`: Repeatedly cycles through child agents until completion criteria or `max_iterations` is reached.
  - Architectural Evolution & Deprecation:
      - In earlier ADK releases, `LoopAgent` was the primary loop construct.
      - In current ADK, graph-based `Workflow` (see `loop_agent_01_workflow`) is preferred because
        it provides explicit directed cyclic edges, conditional break edges, and richer observability.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Autonomous code writing & self-correction, system design critique, automated essay revision.
"""
import os

from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent

# =====================================================================
# 1. Step 1: Initial Architecture Draft Agent
# =====================================================================
# Runs once before the loop begins to create the baseline system design.
basic_agent = LlmAgent(
    name="BasicArchAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Proposes initial system architecture designs.",
    instruction=(
        "You are a software architect. Propose a clear, foundational system design "
        "for the user's requested application scenario."
    ),
    output_key="basic_arch_output",
)

# =====================================================================
# 2. Step 2a (Loop): Critique Specialist
# =====================================================================
# Analyzes the design for bottlenecks, single points of failure, and security issues.
critique_design_agent = LlmAgent(
    name="critique_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Critiques architecture designs for scalability, reliability, and security.",
    instruction="""You are an expert system architecture critic.
Analyze the architecture design below and highlight up to 3 major scalability or reliability concerns:

### Baseline Design:
{basic_arch_output}""",
    output_key="critique_output",
)

# =====================================================================
# 2. Step 2b (Loop): Refinement Specialist
# =====================================================================
# Updates the design to address critique comments.
refine_design_agent = LlmAgent(
    name="refine_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Refines architecture designs incorporating critic feedback.",
    instruction="""You are a senior system architect.
Review the critique comments and update the design to resolve the identified bottlenecks:

### Current Design:
{basic_arch_output}

### Critique Feedback:
{critique_output}

If the design is already optimal, state 'The design is complete and robust.'
Otherwise, provide the updated, hardened architecture.""",
    output_key="basic_arch_output",  # Updates the design in session.state for the next cycle
)

# =====================================================================
# 3. Iterative Refinement Loop
# =====================================================================
# Cycles critique -> refine up to max_iterations.
loop_agent = LoopAgent(
    name="refinement_loop_agent",
    sub_agents=[critique_design_agent, refine_design_agent],
    max_iterations=2,  # Guardrail preventing infinite looping
    # 💡 Learning Note:
    # Modern ADK projects should prefer `google.adk.workflow.Workflow` with cyclic edges
    # for finer-grained conditional termination logic.
)

# =====================================================================
# 4. Root Pipeline: Baseline Generation followed by Iterative Loop
# =====================================================================
root_agent = SequentialAgent(
    name="system_design_pipeline",
    description="Generates an initial system design and iterates through refinement cycles.",
    sub_agents=[basic_agent, loop_agent],
)
