"""ADK Loop Workflow Web Entry Point.

This script defines the agent workflow to be executed on the ADK Web UI
(using the `adk web` command). 

Unlike the offline runner scripts (`agent_noweb.py` and `agent_noweb_simpler.py`),
this file does not contain manual session orchestration, runners, or CLI event 
loops. The ADK Web platform automatically detects the global `root_agent` variable
defined at the end of this file, runs it asynchronously, manages user sessions,
and streams the interaction directly to the browser.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.workflow import Workflow
from google.adk.events import Event
from google.adk.agents.context import Context
from google.genai import types

# =====================================================================
# STEP 1: DEFINE THE AGENTS
# =====================================================================

# 1. Basic Architecture Agent
# Proposes the initial design based on the user's prompt.
basic_agent = LlmAgent(
    name="BasicArchagent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="""You are an agent specialized in the software architecture.
You need to propose basic system design for the given scenario""",
    output_key="basic_arch_output"
)

# 2. Critique Agent
# Evaluates the proposed design and offers suggestions.
critique_design_agent = LlmAgent(
    name="critique_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="""You are an agent specialized in critiquing software architecture designs.
You need to critique the provided design and suggest improvements for scalability, maintainability, and performance.

**Input**:
{basic_arch_output}
""",
    output_key="critique_output"
)

# 3. Refine Agent
# Uses the critique to improve the design.
refine_design_agent = LlmAgent(
    name="refine_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), 
    instruction="""You are an agent specialized in refining the given architecture design.
IF the design is good, you should return the design as is with the phrase "The design is good"
Else, you need to refine the provided design based on the critique and suggest improvements for scalability, maintainability, and performance.

**Input**:
{basic_arch_output}
{critique_output}
""",
)


# =====================================================================
# STEP 2: DEFINE WORKFLOW NODES & ROUTERS
# =====================================================================

# Router function to decide whether to loop back for another refinement or exit.
def check_refinement(node_input: str, ctx: Context) -> Event:
  # Increments loop iteration count stored in the session state
  iterations = ctx.state.get("iterations", 0) + 1
  state_delta = {"iterations": iterations}
  
  # Check if we should terminate or loop again
  if "The design is good" in node_input or iterations >= 3:
    return Event(output=node_input, route="good", state=state_delta)
  else:
    return Event(output=node_input, route="refine", state=state_delta)

# Terminal Node
# Returning a structured Event containing types.Content.
# This ensures that the final response is properly categorized as coming
# from the model role, allowing it to render beautifully in the web chat bubbles.
def final_design(node_input: str) -> Event:
  content = types.Content(role="model", parts=[types.Part(text=node_input)])
  return Event(content=content, output=node_input)


# =====================================================================
# STEP 3: DEFINE THE WORKFLOW GRAPH & EXPOSE THE ROOT AGENT
# =====================================================================

# The Workflow class builds a directed graph defining how execution flows.
workflow = Workflow(
    name="architecture_workflow",
    edges=[
        ("START", basic_agent),
        (basic_agent, critique_design_agent),
        (critique_design_agent, refine_design_agent),
        (refine_design_agent, check_refinement),
        (check_refinement, {
            "refine": critique_design_agent,  # Loop back
            "good": final_design,              # Terminate
        })
    ]
)

# CRITICAL: The `adk web` platform automatically imports this file and
# expects to find a global variable named `root_agent`.
root_agent = workflow
