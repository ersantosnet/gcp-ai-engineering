"""Lesson: Ambient Agents in ADK - Event-Based Triggers.

Demonstrates creating an Ambient Agent designed to run as a background worker
reacting to Cloud Events, Google Cloud Pub/Sub queue messages, and Eventarc webhooks
(enabled via `adk api_server --trigger_sources "pubsub,eventarc"`).
"""

from google.adk.agents import LlmAgent


def record_event_audit(event_type: str, resource_id: str, status: str) -> dict:
  """Records the processing audit log for an ambient cloud event.

  Args:
      event_type: The type of trigger event (e.g. 'google.storage.object.finalize', 'pubsub.message').
      resource_id: The identifier of the cloud resource or file processed.
      status: Processing outcome ('PROCESSED', 'FLAGGED_FOR_REVIEW', 'SKIPPED').

  Returns:
      dict: Audit confirmation.
  """
  print(f"\n📝 [Ambient Audit] Event '{event_type}' on '{resource_id}' -> Status: {status}")
  return {
      "audit_id": "AUDIT-EVT-77192",
      "event_type": event_type,
      "resource_id": resource_id,
      "status": status,
  }


root_agent = LlmAgent(
    name="AmbientEventProcessor",
    model="gemini-2.5-flash",
    description="Background event processor that handles Pub/Sub messages and Eventarc CloudEvents.",
    instruction=(
        "You are an ambient automated cloud event processor. Analyze incoming event payloads "
        "(such as file uploads to Cloud Storage or queue messages). Extract the event type, "
        "bucket/resource ID, and size. Use record_event_audit to log processing results. "
        "Keep your output structured, brief, and actionable."
    ),
    tools=[record_event_audit],
)
