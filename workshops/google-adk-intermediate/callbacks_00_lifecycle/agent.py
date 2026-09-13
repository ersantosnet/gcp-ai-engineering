"""Lesson: Agent Lifecycle Callbacks.

Demonstrates `before_agent_callback` and `after_agent_callback` using
`CallbackContext` for execution timing, state pre-population, and audit logging.
"""

import time
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext


# 1. Before Agent Callback: runs immediately before the agent processes a turn
def on_agent_start(callback_context: CallbackContext):
  print(f"\n[Lifecycle Callback] 🚀 Agent '{callback_context.agent_name}' starting run.")
  # Store start timestamp in session.state for duration calculation
  callback_context.state["turn_start_time"] = time.time()
  # Returning None allows execution to proceed normally
  return None


# 2. After Agent Callback: runs immediately after the agent finishes its turn
def on_agent_end(callback_context: CallbackContext):
  start_time = callback_context.state.get("turn_start_time", time.time())
  duration = time.time() - start_time
  print(
      f"[Lifecycle Callback] 🏁 Agent '{callback_context.agent_name}' finished in"
      f" {duration:.2f}s."
  )
  callback_context.state["last_run_duration_sec"] = round(duration, 3)
  return None


# Configure agent with lifecycle hooks
root_agent = LlmAgent(
    name="lifecycle_demo_agent",
    model="gemini-2.5-flash",
    description="An agent instrumented with lifecycle timing and audit callbacks",
    instruction=(
        "You are a helpful assistant. Provide concise, clear answers to the user's questions."
    ),
    before_agent_callback=on_agent_start,
    after_agent_callback=on_agent_end,
)
