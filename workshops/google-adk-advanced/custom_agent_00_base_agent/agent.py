"""Module: custom_agent_00_base_agent / agent.py

Demonstrates creating custom orchestration algorithms by directly subclassing
ADK's `BaseAgent` and implementing `_run_async_impl(self, ctx)`.

Concepts Covered:
  - `BaseAgent` Subclassing: The foundational class from which all ADK agents (`LlmAgent`, `Workflow`, and legacy `@deprecated` `SequentialAgent` / `ParallelAgent`) inherit.
  - Imperative Control (`_run_async_impl`): Yielding `Event` streams asynchronously,
    enabling arbitrary custom routing, retry logic, voting consensus, or cascading fallbacks.
  - Pydantic BaseModel Inheritance: `BaseAgent` inherits from Pydantic `BaseModel`, so all child fields
    (`primary: LlmAgent`, `backup: LlmAgent`) must include type annotations.
  - Sub-Agent Registration: Declaring `sub_agents=[...]` ensures child agents appear in ADK Web UI
    inspection graphs and session history.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Model cascade routing (cheap model first -> expensive reasoning model on fallback),
  majority-vote ensemble agents, and custom domain-specific state machine orchestrators.
"""
import os

from typing import AsyncGenerator
from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
from google.adk.events import Event

# =====================================================================
# 1. Primary Fast Worker Agent
# =====================================================================
primary_worker = LlmAgent(
    name="PrimaryAssistant",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Primary fast assistant for standard inquiries.",
    instruction=(
        "You are a concise assistant. If asked an extremely deep question outside standard "
        "knowledge or requiring PhD-level proofs, reply strictly with: 'CANNOT_ANSWER_CONFIDENTLY'."
    ),
)

# =====================================================================
# 2. Secondary Backup Specialist Agent
# =====================================================================
backup_worker = LlmAgent(
    name="BackupSpecialist",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Senior backup specialist invoked when the primary agent signals uncertainty.",
    instruction=(
        "You are a senior distinguished specialist. You are called when the primary assistant "
        "signals uncertainty. Provide an authoritative, exhaustive, step-by-step explanation."
    ),
)


# =====================================================================
# 3. Custom Orchestrator Subclassing BaseAgent
# =====================================================================
class CustomFallbackAgent(BaseAgent):
  """Custom orchestrator that intercepts primary worker events and activates a backup agent if needed."""

  # Pydantic field annotations
  primary: LlmAgent
  backup: LlmAgent

  async def _run_async_impl(
      self,
      ctx: InvocationContext,
  ) -> AsyncGenerator[Event, None]:
    """Core async generator executing custom orchestration logic.

    Args:
        ctx: InvocationContext providing session state, user message, and runtime services.

    Yields:
        Event objects streamed back to the runner and UI.
    """
    last_text = ""
    yielded_events: list[Event] = []

    # Step 1: Run the primary fast worker
    async for event in self.primary.run_async(ctx):
      yielded_events.append(event)
      if event.content and event.content.parts:
        last_text = event.content.parts[0].text

    # Step 2: Evaluate custom condition for fallback cascade
    if "CANNOT_ANSWER_CONFIDENTLY" in last_text:
      print("\n⚡ [Custom Agent Logic] ⚠️ Primary agent uncertain. Activating BackupSpecialist...")
      # Yield events from the authoritative backup worker instead
      async for event in self.backup.run_async(ctx):
        yield event
    else:
      # Step 3: Primary answered satisfactorily; emit its events to client
      for event in yielded_events:
        yield event


# =====================================================================
# 4. Expose Root Agent
# =====================================================================
root_agent = CustomFallbackAgent(
    name="fallback_orchestrator",
    description="A custom model-cascade agent that falls back to BackupSpecialist on uncertainty.",
    primary=primary_worker,
    backup=backup_worker,
    sub_agents=[primary_worker, backup_worker],
)
