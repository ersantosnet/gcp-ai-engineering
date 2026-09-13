"""Lesson: Custom Agents via `BaseAgent` Subclassing.

Demonstrates creating custom orchestration logic by inheriting directly from
`google.adk.agents.BaseAgent` and implementing `_run_async_impl(self, ctx)`.
Implements an automated Fallback Orchestrator that queries a primary model,
and if the response contains uncertain/unhandled keywords, automatically triggers
a secondary backup model.
"""

from typing import AsyncGenerator
from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
from google.adk.events import Event

# 1. Primary fast assistant
primary_worker = LlmAgent(
    name="PrimaryAssistant",
    model="gemini-2.5-flash",
    description="Primary assistant for standard inquiries",
    instruction=(
        "You are a concise assistant. If you cannot answer a complex query with high confidence, "
        "reply strictly with the exact phrase: 'CANNOT_ANSWER_CONFIDENTLY'."
    ),
)

# 2. Secondary backup specialist (deep reasoning)
backup_worker = LlmAgent(
    name="BackupSpecialist",
    model="gemini-2.5-flash",
    description="Backup specialist with in-depth explanations",
    instruction=(
        "You are a senior specialist called when the primary assistant cannot answer. "
        "Provide a comprehensive, authoritative explanation."
    ),
)


# 3. Custom Orchestrator extending BaseAgent
class CustomFallbackAgent(BaseAgent):
  """Custom orchestrator that intercepts primary worker events and activates a backup agent if needed."""

  primary: LlmAgent
  backup: LlmAgent

  async def _run_async_impl(
      self, ctx: InvocationContext
  ) -> AsyncGenerator[Event, None]:
    last_text = ""
    yielded_events: list[Event] = []

    # Run primary worker
    async for event in self.primary.run_async(ctx):
      yielded_events.append(event)
      if event.content and event.content.parts:
        last_text = event.content.parts[0].text

    # Check if primary worker was able to answer
    if "CANNOT_ANSWER_CONFIDENTLY" in last_text:
      print("\n[Custom Agent Logic] ⚠️ Primary agent uncertain. Activating BackupSpecialist...")
      # Yield events from backup worker
      async for event in self.backup.run_async(ctx):
        yield event
    else:
      # Primary answered successfully: yield its events
      for event in yielded_events:
        yield event


# Expose root agent for ADK Web
root_agent = CustomFallbackAgent(
    name="fallback_orchestrator",
    primary=primary_worker,
    backup=backup_worker,
    sub_agents=[primary_worker, backup_worker],
)
