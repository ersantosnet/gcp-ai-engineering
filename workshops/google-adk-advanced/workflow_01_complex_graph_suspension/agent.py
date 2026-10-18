"""Module: workflow_01_complex_graph_suspension / agent.py

Demonstrates complex graph workflows with multi-category intent routing and
node-level suspension using `RequestInput` and `Context.resume_inputs`.

Concepts Covered:
  - Multi-Category Intent Classification: LLM node tags user requests (BUG, CUSTOMER_SUPPORT, LOGISTICS).
  - Graph Router Node: Pure Python function evaluating classification output and dispatching edges.
  - Node Suspension (`RequestInput`): An entire graph node can halt execution, yielding a `RequestInput`
    event that pauses the entire workflow until human operator input is provided.
  - Node Resumption (`ctx.resume_inputs`): When the runner receives user input, it re-enters the suspended
    node with `ctx.resume_inputs` populated, allowing execution to resume exactly where it stopped.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Critical incident response (approving production database schema migrations or hotfix rollouts),
  high-value procurement approvals, and compliance verification checkpoints in automated pipelines.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event, RequestInput
from google.adk.workflow import FunctionNode, Workflow
from google.genai import types

# =====================================================================
# 1. Intent Classifier Agent
# =====================================================================
classifier = LlmAgent(
    name="classifier",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Categorizes inbound requests into BUG, CUSTOMER_SUPPORT, or LOGISTICS.",
    instruction=(
        'Classify the user message into one category: "BUG", "CUSTOMER_SUPPORT", or "LOGISTICS". '
        'Output only the category name.'
    ),
    output_key="classification_output",
)


# =====================================================================
# 2. Graph Router Node
# =====================================================================
def router(node_input: str, ctx: Context) -> Event:
  """Inspects classification output and determines the next execution route."""
  text = str(node_input).upper()
  if "BUG" in text:
    return Event(output=node_input, route="BUG")
  elif "LOGISTICS" in text:
    return Event(output=node_input, route="LOGISTICS")
  return Event(output=node_input, route="CUSTOMER_SUPPORT")


# =====================================================================
# 3. Branch Handlers
# =====================================================================
def customer_support_handler(node_input: str) -> Event:
  """Handles general customer service routing."""
  message = f"💬 [Customer Support] Routing inquiry to tier-2 support queue: {node_input}"
  return Event(content=types.Content(role="model", parts=[types.Part(text=message)]), output=message)


def logistics_handler(node_input: str) -> Event:
  """Handles supply chain and delivery routing."""
  message = f"📦 [Logistics Desk] Dispatching order and shipping lookup: {node_input}"
  return Event(content=types.Content(role="model", parts=[types.Part(text=message)]), output=message)


def bug_handler(node_input: str, ctx: Context):
  """Bug handler with Human-in-the-Loop node suspension.

  If human operator approval has not been received, yields `RequestInput` to interrupt
  the node and suspend the workflow. When resumed with user input, completes triage.
  """
  # Check if execution was resumed with operator input
  resume_input = ctx.resume_inputs.get("bug_approval") if ctx.resume_inputs else None

  if resume_input is None:
    # First entry: Suspend workflow and wait for human operator approval
    print("\n⏸️ [Workflow Engine] Critical bug detected. Emitting RequestInput to suspend graph node...")
    yield RequestInput(
        interrupt_id="bug_approval",
        message="⚠️ CRITICAL BUG DETECTED: Do you authorize deploying a hotfix patch to production? (YES/NO)",
    )
    return

  # Resumed entry: Process the operator's response
  decision = str(resume_input).strip().upper()
  if "YES" in decision:
    message = f"🚀 [Bug Triage] Hotfix authorized by operator! Deploying emergency patch for: {node_input}"
  else:
    message = f"🛑 [Bug Triage] Hotfix rejected by operator. Escalating to engineering lead."

  yield Event(
      content=types.Content(role="model", parts=[types.Part(text=message)]),
      output=message,
  )


# =====================================================================
# 4. Construct Complex Directed Workflow Graph
# =====================================================================
root_agent = Workflow(
    name="complex_routing_workflow",
    edges=[
        ("START", classifier),
        (classifier, router),
        (
            router,
            {
                "BUG": FunctionNode(func=bug_handler, rerun_on_resume=True),  # Suspends node on first entry, reruns on resume
                "CUSTOMER_SUPPORT": customer_support_handler,
                "LOGISTICS": logistics_handler,
            },
        ),
    ],
)
