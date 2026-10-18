"""Module: actions_00_event_actions / agent.py

Demonstrates runtime execution control signals using `tool_context.actions`
(`skip_summarization` and `escalate`).

Concepts Covered:
  - `tool_context.actions`: Direct control flags set by tools to govern the ADK engine's post-tool behavior.
  - `actions.skip_summarization = True`: Tells ADK to bypass the standard second LLM turn that summarizes
    tool output into natural language. The raw tool return value is emitted directly to the client,
    saving tokens and dramatically cutting response latency for large datasets.
  - `actions.escalate = True`: Signals immediate escalation out of loops or up the agent delegation tree
    when critical conditions or unresolvable exceptions occur.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Streaming high-frequency telemetry/metrics dashboards, data warehouse query dumps,
  and automated emergency SRE escalation incident triggers.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


# =====================================================================
# 1. Tool 1: Fast Raw Payload Delivery (skip_summarization)
# =====================================================================
def get_raw_telemetry(cluster_id: str, tool_context: ToolContext) -> dict:
  """Fetches high-throughput real-time cluster metrics.

  By setting tool_context.actions.skip_summarization = True, the agent
  delivers the raw structured payload directly to the client without
  spending tokens or latency on an unnecessary LLM summarization turn.

  Args:
      cluster_id: Identifier of the Kubernetes/compute cluster.
      tool_context: ADK execution context containing `actions` control flags.

  Returns:
      dict: Raw structured cluster telemetry.
  """
  print(f"📊 [Tool Executed] Fetching raw telemetry for cluster: {cluster_id}")

  # 💡 Instruct ADK runtime to skip the LLM post-processing step
  tool_context.actions.skip_summarization = True

  return {
      "cluster_id": cluster_id,
      "active_nodes": 64,
      "cpu_load_pct": 28.4,
      "memory_free_gib": 512.0,
      "network_io_mbps": 1250.0,
      "health_status": "OPTIMAL",
  }


# =====================================================================
# 2. Tool 2: Programmatic Escalation (escalate)
# =====================================================================
def trigger_emergency_escalation(incident_summary: str, tool_context: ToolContext) -> dict:
  """Escalates an unresolvable incident to human on-call engineers.

  By setting tool_context.actions.escalate = True, the tool signals an
  immediate escalation up the agent hierarchy or breaks out of agent loops.

  Args:
      incident_summary: Brief description of the incident requiring escalation.
      tool_context: ADK execution context.

  Returns:
      dict: Incident ticket confirmation.
  """
  print(f"🚨 [Tool Executed] Triggering emergency escalation: {incident_summary}")

  # 💡 Signal engine to break out of lower-level loops and escalate to root/human
  tool_context.actions.escalate = True

  return {
      "status": "ESCALATED",
      "ticket": "INCIDENT-991",
      "message": "Incident escalated to Site Reliability Engineering (SRE) on-call rotation.",
  }


# =====================================================================
# 3. Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="telemetry_operations_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent demonstrating direct runtime control signals via tool_context.actions.",
    instruction=(
        "You are an infrastructure operations assistant. "
        "When asked for cluster telemetry, use `get_raw_telemetry`. "
        "When an outage or critical infrastructure failure is reported, use `trigger_emergency_escalation`."
    ),
    tools=[get_raw_telemetry, trigger_emergency_escalation],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - tool_context.actions can also be inspected inside workflow router nodes.
)
