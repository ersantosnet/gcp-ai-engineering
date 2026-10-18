"""ADK Loop Workflow Example (Simpler Version).

This script demonstrates how to build a multi-agent loop workflow using the
Google Agent Development Kit (ADK). It defines a team of cooperating agents
that design, critique, and refine a software architecture system, demonstrating:
  1. Defining specialized agents using `LlmAgent`.
  2. Passing data between agents using output keys and string templating.
  3. Dynamic routing and loop control using a Python function with `Context`.
  4. Constructing a stateful agent graph with the `Workflow` class.
  5. Running the workflow offline using an `InMemorySessionService` and `Runner`.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.workflow import Workflow
from google.adk.events import Event
from google.adk.agents.context import Context
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.genai import types
import asyncio
from dotenv import load_dotenv

# Load environment variables (such as GEMINI_API_KEY) from a .env file
load_dotenv()

# Define application and session constants.
# In a production app, these would identify the specific user and their conversation history.
APP_NAME = "loop_agent_00_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


# =====================================================================
# STEP 1: DEFINE THE AGENTS
# =====================================================================

# 1. Basic Architecture Agent
# This agent takes the initial user prompt and proposes a draft design.
basic_agent = LlmAgent(
    name="BasicArchagent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="You are an agent specialized in software architecture.\n"
    "You need to propose basic system design for the given scenario",
    # The output of this agent will be stored in the session context under this key.
    # Other agents in the workflow can reference it using {basic_arch_output} in their instructions.
    output_key="basic_arch_output",
)

# 2. Critique Agent
# This agent reviews the draft design and suggests improvements.
critique_design_agent = LlmAgent(
    name="critique_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    # {basic_arch_output} is a placeholder. The ADK framework automatically
    # interpolates the output of `basic_agent` here before sending it to the LLM.
    instruction="""You are an agent specialized in critiquing software architecture designs.
You need to critique the provided design and suggest improvements for scalability, maintainability, and performance.

**Input**:
{basic_arch_output}
""",
    # Store the critique under this key so the Refine Agent can access it.
    output_key="critique_output",
)

# 3. Refine Agent
# This agent receives the original design and the critique, then generates a refined version.
refine_design_agent = LlmAgent(
    name="refine_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    # This instruction references both the original proposal and the critique.
    # It is also instructed to include a specific phrase ("The design is good") if no further changes are needed.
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

# A Router Node in ADK is a standard Python function that determines the next step.
# It receives:
#   - `node_input`: The output of the preceding node (in this case, refine_design_agent).
#   - `ctx`: A `Context` object containing the session state, allowing stateful tracking.
def check_refinement(node_input: str, ctx: Context) -> Event:
  # Retrieve the current loop iteration count from the session state, defaulting to 0, and increment it.
  iterations = ctx.state.get("iterations", 0) + 1
  
  # Prepare a dictionary containing the updated state to be persisted in the session history.
  state_delta = {"iterations": iterations}

  # Check if the refinement agent deemed the design complete, or if we have hit our safety limit (3 iterations).
  if "The design is good" in node_input or iterations >= 3:
    # Route to "good" (which leads to final_design and terminates the workflow)
    return Event(output=node_input, route="good", state=state_delta)
  else:
    # Route to "refine" (which loops back to the critique agent)
    return Event(output=node_input, route="refine", state=state_delta)

# A Terminal Node to finalize the workflow and return the final result.
# Returning a plain string is a simple way to supply the final answer back to the Runner.
def final_design(node_input: str) -> str:
  return node_input


# =====================================================================
# STEP 3: DEFINE THE WORKFLOW GRAPH
# =====================================================================

# The Workflow class builds a directed graph defining how execution flows between agents and nodes.
workflow = Workflow(
    name="architecture_workflow",
    # Edges define transition paths:
    #   - ("START", node) indicates where execution begins.
    #   - (node_a, node_b) indicates that node_b runs immediately after node_a.
    #   - (router_node, dict) defines conditional routing. The workflow transitions to
    #     the dictionary value matching the `route` string returned by the router's Event.
    edges=[
        ("START", basic_agent),
        (basic_agent, critique_design_agent),
        (critique_design_agent, refine_design_agent),
        (refine_design_agent, check_refinement),
        (check_refinement, {
            "refine": critique_design_agent,  # Loop back to critique
            "good": final_design,              # Complete and transition to final node
        }),
    ],
)


# =====================================================================
# STEP 4: EXECUTE THE WORKFLOW
# =====================================================================

async def main(query: str):
  # 1. Initialize an in-memory session service (ideal for CLI apps/testing).
  session_service = InMemorySessionService()
  
  # 2. Create a session to house the conversational context and state.
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 3. Create a Runner instance. The Runner manages orchestration, session history, 
  #    and triggers execution of the agent workflow.
  runner = Runner(
      app_name=APP_NAME, agent=workflow, session_service=session_service
  )

  # 4. Wrap the user query in the standard GenAI Content format.
  content = types.Content(role="user", parts=[types.Part(text=query)])
  
  # 5. Execute the workflow asynchronously.
  #    The runner returns an async generator yielding intermediate and final responses.
  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  # 6. Iterate over the streamed responses to capture and print the final output.
  last_response = ""
  async for response in responses:
    if response.output:
      last_response = str(response.output)
  print(f"Agent response: {last_response}")
  return last_response


if __name__ == "__main__":
  # Execute the main async entry point with a sample design scenario
  asyncio.run(main("give me a system design for URL shortening service"))
