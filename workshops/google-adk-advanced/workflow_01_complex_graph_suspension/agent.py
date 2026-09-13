"""Lesson: Advanced Graph Workflows & Node Suspension (RequestInput).

Demonstrates:
1. Multi-category intent classification and routing (Slides 2 & 3).
2. Specialized branch handlers (BUG, CUSTOMER_SUPPORT, LOGISTICS).
3. Human-in-the-Loop workflow suspension via `RequestInput` (Slide 4).
   When `RequestInput` is emitted, the node is interrupted, and the workflow
   suspends execution until user input is provided to resume.
"""

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event, RequestInput
from google.adk.workflow import Workflow
from google.genai import types

# 1. Intent Classifier Agent
classifier = LlmAgent(
    name="classifier",
    model="gemini-2.5-flash",
    description="Categorizes inbound requests into BUG, CUSTOMER_SUPPORT, or LOGISTICS",
    instruction=(
        'Classify the user message into one or more categories: "BUG", "CUSTOMER_SUPPORT", or "LOGISTICS". '
        'If multiple categories apply, reply with a comma-separated list, e.g. "BUG, LOGISTICS".'
    ),
    output_key="classification_output",
)


# 2. Router Node
def router(node_input: str, ctx: Context) -> Event:
  """Inspects classification output and determines the next execution route."""
  text = str(node_input).upper()
  if "BUG" in text:
    return Event(output=node_input, route="BUG")
  elif "CUSTOMER_SUPPORT" in text:
    return Event(output=node_input, route="CUSTOMER_SUPPORT")
  elif "LOGISTICS" in text:
    return Event(output=node_input, route="LOGISTICS")
  return Event(output=node_input, route="CUSTOMER_SUPPORT")


# 3. Branch Handlers
def customer_support_handler(node_input: str) -> Event:
  message = f"💬 [Customer Support] Routing customer inquiry to specialist queue: {node_input}"
  return Event(content=types.Content(role="model", parts=[types.Part(text=message)]), output=message)


def logistics_handler(node_input: str) -> Event:
  message = f"📦 [Logistics Desk] Dispatching shipping and inventory lookup: {node_input}"
  return Event(content=types.Content(role="model", parts=[types.Part(text=message)]), output=message)


def bug_handler(node_input: str, ctx: Context):
  """Bug handler with HITL suspension.

  If human sign-off has not been granted, yields RequestInput to interrupt the node
  and suspend the workflow. When resumed with user input, completes the triage.
  """
  # Check if we were resumed with user input
  resume_input = ctx.resume_inputs.get("bug_approval") if ctx.resume_inputs else None

  if resume_input is None:
    # First entry: Suspend workflow and wait for human operator approval
    yield RequestInput(
        interrupt_id="bug_approval",
        message="⚠️ CRITICAL BUG DETECTED: Do you authorize deploying a hotfix patch? (YES/NO)",
    )
    return

  # Resumed entry: Process the operator's response
  decision = str(resume_input).strip().upper()
  if "YES" in decision:
    message = f"🚀 [Bug Triage] Hotfix authorized by operator! Deploying hotfix patch for: {node_input}"
  else:
    message = f"🛑 [Bug Triage] Hotfix rejected by operator. Escalating to engineering lead."

  yield Event(
      content=types.Content(role="model", parts=[types.Part(text=message)]),
      output=message,
  )


# 4. Construct Complex Directed Workflow Graph
root_agent = Workflow(
    name="complex_routing_workflow",
    edges=[
        ("START", classifier),
        (classifier, router),
        (
            router,
            {
                "BUG": bug_handler,
                "CUSTOMER_SUPPORT": customer_support_handler,
                "LOGISTICS": logistics_handler,
            },
        ),
    ],
)
