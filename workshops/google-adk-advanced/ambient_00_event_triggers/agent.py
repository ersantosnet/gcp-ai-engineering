"""Lesson: Ambient Agents in ADK - Event-Based Background Triggers.

This lesson demonstrates building an **Ambient Agent** in the Google Agent
Development Kit (ADK). Unlike interactive agents that wait for user prompts
in a chat interface, ambient agents run autonomously in the background,
reacting to asynchronous events emitted by cloud infrastructure, message
queues, and webhooks.

Key Architectural Concepts:
----------------------------
1. **Ambient Architecture**:
   Ambient agents operate in "listen-and-react" mode. They are triggered by
   inbound events (e.g. Cloud Storage object finalization, Pub/Sub topic messages,
   monitoring alerts) rather than direct human chat messages.
2. **ADK API Server Trigger Sources**:
   ADK's built-in `api_server` supports event triggers natively:
     adk api_server --trigger_sources "pubsub,eventarc"
   This automatically provisions push endpoints that decode incoming envelopes
   and feed payloads to the agent.
3. **Ephemeral vs. Persistent Sessions**:
   Each ambient event typically receives a unique, ephemeral session UUID
   (e.g., `ambient-evt-<uuid>`). Once the event is processed and audit-logged,
   the session state can be archived or discarded, ensuring isolation and idempotency.
4. **Tool Execution in Ambient Workflows**:
   The agent autonomously decides which tools to invoke based on the event payload,
   such as logging audit trails, dispatching alerts, or transforming data.

Usage:
------
- Web UI / ADK API Server:
    adk web
    adk api_server --trigger_sources "pubsub,eventarc"
- Standalone / Terminal simulation:
    uv run python agent_noweb.py
"""
import os

from google.adk.agents import LlmAgent


def record_event_audit(event_type: str, resource_id: str, status: str) -> dict:
  """Records an enterprise audit log entry for a processed ambient cloud event.

  In enterprise event-driven architectures, ambient agents must maintain
  tamper-evident audit trails documenting when events were handled, what
  resources were impacted, and whether any automated actions were taken.

  Args:
      event_type: The canonical CloudEvent or Pub/Sub event type (e.g.,
        'google.storage.object.finalize', 'pubsub.message').
      resource_id: The identifier or URI of the cloud resource processed
        (e.g., 'gs://customer-billing-prod/invoices/run_01.csv').
      status: Processing outcome ('PROCESSED', 'FLAGGED_FOR_REVIEW',
        'SKIPPED').

  Returns:
      dict: Structured audit confirmation including a tracking audit_id.
  """
  print(
      f"\n📝 [Ambient Audit Log] Event: '{event_type}' on Resource:"
      f" '{resource_id}' -> Status: {status}"
  )
  return {
      "audit_id": "AUDIT-EVT-77192",
      "event_type": event_type,
      "resource_id": resource_id,
      "status": status,
      "compliance_check": "PASSED",
  }


# ==============================================================================
# Agent Definition
# ==============================================================================
# An ambient agent configured to process incoming system events.
# Notice the clear, deterministic instruction guiding the model to extract
# key fields and invoke record_event_audit to acknowledge the event.
root_agent = LlmAgent(
    name="AmbientEventProcessor",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description=(
        "Autonomous ambient agent that processes incoming cloud events,"
        " Pub/Sub messages, and Eventarc webhooks."
    ),
    instruction=(
        "You are an ambient automated cloud event processor. Analyze incoming"
        " event payloads (such as file uploads to Cloud Storage or queue"
        " messages). Extract the event type, bucket/resource ID, and payload"
        " size. Use the `record_event_audit` tool to log processing results."
        " Keep your final summary structured, brief, and actionable."
    ),
    tools=[record_event_audit],
)

# ==============================================================================
# 💡 Learning Note: Other Popular & Useful Parameters for Ambient Agents
# ==============================================================================
# When deploying production ambient agents with ADK, consider these patterns:
#
# 1. `output_schema` (Pydantic Model):
#    - For machine-to-machine event pipelines, enforce a strict JSON output
#      schema (e.g. `output_schema=EventProcessingResult`) so downstream services
#      or Pub/Sub dead-letter queues can consume the result without text parsing.
#
# 2. `generate_content_config` (types.GenerateContentConfig):
#    - `temperature=0.0`: Event processing requires deterministic, rule-based
#      evaluation; zero temperature eliminates creative divergence.
#    - `safety_settings`: Standardize safety thresholds appropriate for
#      background log/data processing.
#
# 3. `sub_agents`:
#    - Complex ambient pipelines can route events through specialized sub-agents:
#      e.g., root triage agent -> security scanning agent -> data transform agent.
#
# 4. `adk api_server` Flags:
#    - `--trigger_sources "pubsub,eventarc"`: Enables native push webhook endpoints.
#    - `--port 8080`: Standard Cloud Run listening port.
#    - `--session_service_uri`: Directs state to Cloud SQL / Spanner for distributed
#      ambient worker fleets.
# ==============================================================================
