"""Lesson: Graph Workflow Conditional Branching (Router Node).

Demonstrates conditional branching in `google.adk.workflow.Workflow`.
A router function evaluates user input and returns an `Event` with a `route`
attribute, dynamically dispatching execution down different graph paths.
"""

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow

# Branch A: Urgent production outage handler
urgent_incident_agent = LlmAgent(
    name="UrgentIncidentAgent",
    model="gemini-2.5-flash",
    description="Handles high-severity production outages and emergency incidents",
    instruction=(
        "You are an incident commander for critical production outages. "
        "Provide direct, high-priority emergency triage steps immediately."
    ),
)

# Branch B: Standard non-critical inquiry handler
standard_inquiry_agent = LlmAgent(
    name="StandardInquiryAgent",
    model="gemini-2.5-flash",
    description="Handles general support questions and non-urgent inquiries",
    instruction=(
        "You are a general support assistant. Provide thorough, friendly, and helpful guidance."
    ),
)


# Router Node: Evaluates input text and selects route path
def triage_router(node_input: str, ctx: Context) -> Event:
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


# Define Graph Workflow with branching dictionary
workflow = Workflow(
    name="triage_workflow",
    edges=[
        ("START", triage_router),
        (
            triage_router,
            {
                "urgent": urgent_incident_agent,  # Path 1
                "standard": standard_inquiry_agent,  # Path 2
            },
        ),
    ],
)

root_agent = workflow
