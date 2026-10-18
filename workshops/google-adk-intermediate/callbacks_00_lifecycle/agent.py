"""Module: callbacks_00_lifecycle / agent.py

Demonstrates ADK agent lifecycle hooks: `before_agent_callback` and `after_agent_callback`.

Concepts Covered:
  - Lifecycle Hooks: Intercepting execution immediately before and after an agent processes a turn.
  - `CallbackContext`: Provides read/write access to `callback_context.state`, `callback_context.agent_name`,
    and session metadata.
  - Short-Circuiting: If `before_agent_callback` returns a `types.Content` object instead of `None`,
    the LLM call is completely bypassed, returning that content directly.
  - Audit & Telemetry: Recording wall-clock durations and invocation counts in session state.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Production APM (Application Performance Monitoring), emitting metrics to Cloud Monitoring/Datadog,
  pre-populating user context from enterprise identity tokens, audit logging.
"""
import os

import time
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext


# =====================================================================
# 1. Before Agent Callback (Pre-Execution Hook)
# =====================================================================
def on_agent_start(callback_context: CallbackContext):
  """Runs immediately before the agent calls the model or tools.

  Args:
      callback_context: ADK callback context containing agent name and session state.

  Returns:
      None to proceed with normal execution, or types.Content to short-circuit.
  """
  print(f"\n⏱️ [Lifecycle Hook] 🚀 Agent '{callback_context.agent_name}' starting execution.")
  # Record the start timestamp into session state
  callback_context.state["turn_start_time"] = time.time()
  return None


# =====================================================================
# 2. After Agent Callback (Post-Execution Hook)
# =====================================================================
def on_agent_end(callback_context: CallbackContext):
  """Runs immediately after the agent finishes its response turn.

  Args:
      callback_context: ADK callback context.

  Returns:
      None to preserve the agent's output, or types.Content to override it.
  """
  start_time = callback_context.state.get("turn_start_time", time.time())
  duration = time.time() - start_time
  print(
      f"⏱️ [Lifecycle Hook] 🏁 Agent '{callback_context.agent_name}' finished in {duration:.3f}s."
  )
  # Persist telemetry in state
  callback_context.state["last_run_duration_sec"] = round(duration, 3)
  return None


# =====================================================================
# 3. Agent Definition with Lifecycle Callbacks
# =====================================================================
root_agent = LlmAgent(
    name="lifecycle_demo_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent instrumented with lifecycle timing and audit callbacks.",
    instruction=(
        "You are a helpful cybersecurity assistant. "
        "Provide concise, clear answers to the user's questions in 2-3 sentences."
    ),
    before_agent_callback=on_agent_start,
    after_agent_callback=on_agent_end,
    # 💡 Learning Note: Other Popular & Useful Callback Options
    # - before_tool_callback / after_tool_callback: Intercept tool calls specifically (see callbacks_01_tool_guardrails).
    # - before_model_callback / after_model_callback: Intercept LLM API payloads specifically (see callbacks_02).
)
