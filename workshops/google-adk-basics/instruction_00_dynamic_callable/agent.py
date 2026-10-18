"""Lesson: Dynamic Runtime Instructions via Python Callables.

Demonstrates supplying a Python callable to `instruction` instead of a static string.
ADK re-evaluates this callable on *every turn*, injecting real-time session state,
active timestamps, user tier metadata, and localized business rules.

Usage:
  - Interactive UI: `adk web`
  - Standalone CLI: `uv run python agent_noweb.py`
"""
import os

from datetime import datetime, timezone
from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext


# -----------------------------------------------------------------------------
# Dynamic Instruction Callable
# -----------------------------------------------------------------------------
# The callable receives `ReadonlyContext`, providing read access to:
#   - context.state: Active key-value session state
#   - context.user_id: Current user identifier
#   - context.session_id: Active session UUID
def dynamic_instruction_provider(context: ReadonlyContext) -> str:
    """Generates customized system instructions dynamically on every conversation turn."""
    # 1. Inject real-time system clock (grounding temporal reasoning)
    current_time_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # 2. Extract dynamic session state variables
    user_tier = context.state.get("user_tier", "Standard")
    preferred_lang = context.state.get("preferred_language", "English")

    return (
        f"You are an enterprise concierge assistant.\n"
        f"Current system timestamp: {current_time_utc}.\n"
        f"User Tier: {user_tier}.\n"
        f"Preferred Language: {preferred_lang}.\n"
        f"Always greet the user by acknowledging their '{user_tier}' tier and confirm the current time."
    )


# -----------------------------------------------------------------------------
# Agent Definition with Dynamic Callable
# -----------------------------------------------------------------------------
root_agent = LlmAgent(
    name="dynamic_instruction_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent whose system instructions are dynamically generated at runtime via a Python callable.",
    # Passing a function reference (not a string):
    instruction=dynamic_instruction_provider,
    # -------------------------------------------------------------------------
    # 💡 Learning Note: Real-World Use Cases for Dynamic Instructions:
    # -------------------------------------------------------------------------
    # 1. Multi-Tenant SaaS: Dynamically load company policies or account rules per user.
    # 2. Ephemeral Context: Inject time of day, active holidays, or live system maintenance alerts.
    # 3. Security/Role-Based Access: Tailor the agent persona based on the caller's auth role (Admin vs Guest).
)
