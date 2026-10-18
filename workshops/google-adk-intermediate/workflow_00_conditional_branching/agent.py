"""Module: workflow_00_conditional_branching / agent.py

Demonstrates deterministic conditional branching in graph workflows using
ADK's `Workflow` and router function nodes returning routed `Event` objects.

Concepts Covered:
  - Graph Router Function: Pure Python function returning `Event(output=..., route=...)`.
  - Conditional Edge Mappings: Associating route string keys with destination target agents:
      `(router_func, {"urgent": urgent_agent, "standard": standard_agent})`
  - Deterministic Control: Enforcing deterministic business rules (e.g. keywords, regex, SLAs)
    at the routing layer without relying solely on LLM prompt obedience.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  ITSM support desks (Sev-1 incident commander routing vs. general FAQ), compliance triage,
  financial transactions (fraud check branch vs standard approval branch).
"""
import os

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow

# =====================================================================
# 1. Target Branch Agents
# =====================================================================
# Branch A: Critical Outage / Incident Commander
urgent_incident_agent = LlmAgent(
    name="UrgentIncidentAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Handles high-severity production outages and emergency incidents.",
    instruction=(
        "You are an incident commander for critical production outages. "
        "Provide direct, high-priority emergency triage steps immediately. "
        "Maintain calm, decisive, and actionable communication."
    ),
)

# Branch B: Standard Customer Support
standard_inquiry_agent = LlmAgent(
    name="StandardInquiryAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Handles general support questions and non-urgent inquiries.",
    instruction=(
        "You are a general support assistant. Provide thorough, friendly, and helpful guidance."
    ),
)


# =====================================================================
# 2. Router Node (Deterministic Decision Logic)
# =====================================================================
def triage_router(node_input: str, ctx: Context) -> Event:
  """Inspects the inbound message and determines the graph route string.

  Args:
      node_input: Inbound text payload arriving from the previous node (START).
      ctx: Execution Context containing session state, app name, etc.

  Returns:
      Event: Bundles the output payload with the chosen `route` key ('urgent' | 'standard').
  """
  text = str(node_input).lower()
  urgent_keywords = [
      "outage",
      "production down",
      "urgent",
      "sev-1",
      "emergency",
      "critical",
  ]
  if any(kw in text for kw in urgent_keywords):
    return Event(output=node_input, route="urgent")
  return Event(output=node_input, route="standard")


# =====================================================================
# 3. Workflow Definition with Dictionary-Based Branching
# =====================================================================
# The edges list defines:
# 1. ("START", triage_router): Inbound query enters router first.
# 2. (triage_router, {...}): Maps route keys to destination agents.
root_agent = Workflow(
    name="triage_workflow",
    edges=[
        ("START", triage_router),
        (
            triage_router,
            {
                "urgent": urgent_incident_agent,    # Dispatched when route == "urgent"
                "standard": standard_inquiry_agent,  # Dispatched when route == "standard"
            },
        ),
    ],
    # 💡 Learning Note: Other Useful Options
    # - Router functions can also return `state_delta` in the Event to record audit trails in session.state.
    # - Branches can converge back to a single agent node after branch execution completes.
)
