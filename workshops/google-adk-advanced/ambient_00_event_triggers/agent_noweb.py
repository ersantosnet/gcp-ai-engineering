"""Lesson: Ambient Agents in ADK - Standalone Terminal Runner.

This script simulates the complete end-to-end lifecycle of an ambient event
trigger without requiring a web browser or live Cloud Pub/Sub connection:

Lifecycle Steps:
----------------
1. **Inbound Event Reception**: An external system (e.g. Cloud Storage) publishes
   an event to a Pub/Sub topic with Base64 encoding.
2. **Push Endpoint Envelope Decoding**: The push handler decodes the Base64 payload
   into raw JSON, identical to how `adk api_server --trigger_sources pubsub` works.
3. **Session Provisioning**: A fresh ephemeral session UUID is generated per event
   to guarantee isolation and prevent cross-event state contamination.
4. **Agent Execution & Tool Calling**: The ambient agent parses the event metadata
   and autonomously calls `record_event_audit` to log the outcome.
5. **HTTP 200 Acknowledgment**: Once processing succeeds, the worker returns an
   HTTP 200 response, acknowledging the message and removing it from the queue.

Usage:
------
    uv run python agent_noweb.py
"""

import asyncio
import json
import uuid
try:
  from dotenv import load_dotenv
  load_dotenv()
except ImportError:
  pass

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import the shared root_agent from agent.py (single source of truth)
from agent import root_agent, record_event_audit
from simulate_event import create_pubsub_push_payload, decode_pubsub_payload


async def main():
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print("=" * 75)
  print("⚡ ADK Ambient Agents: Background Event Trigger Simulation")
  print("=" * 75)

  # --------------------------------------------------------------------------
  # Step 1: Simulate an Inbound Cloud Pub/Sub Push Message
  # --------------------------------------------------------------------------
  raw_event_data = {
      "bucket": "customer-billing-uploads-prod",
      "object_name": "batches/2026-09-13/settlement_run_01.csv",
      "size_bytes": 4820100,
      "event_type": "google.storage.object.finalize",
  }

  print("\n[Step 1/5] Inbound Event Emission:")
  print(f"  Emitting simulated event from GCS: {raw_event_data['object_name']}")
  pubsub_payload = create_pubsub_push_payload(raw_event_data)
  print("  📬 Received Push Envelope from Cloud Pub/Sub subscription.")

  # --------------------------------------------------------------------------
  # Step 2: Decode Base64 Payload Envelope
  # --------------------------------------------------------------------------
  print("\n[Step 2/5] Payload Envelope Decoding:")
  decoded_event = decode_pubsub_payload(pubsub_payload)
  print(f"  🔓 Decoded Event Data:\n     {json.dumps(decoded_event, indent=5)}")

  # --------------------------------------------------------------------------
  # Step 3: Provision Fresh Ephemeral Session
  # --------------------------------------------------------------------------
  # In ambient event systems, each incoming event receives a unique session UUID
  # to guarantee idempotency and avoid state bleed between background jobs.
  session_id = f"ambient-evt-{uuid.uuid4().hex[:8]}"
  user_id = "ambient-eventarc-service-account"
  app_name = "ambient_agent_workshop"

  print("\n[Step 3/5] Ephemeral Session Provisioning:")
  print(f"  Session ID : {session_id}")
  print(f"  Actor      : {user_id}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name=app_name
  )

  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=app_name,
  )

  # --------------------------------------------------------------------------
  # Step 4: Dispatch Event to Ambient Agent
  # --------------------------------------------------------------------------
  event_prompt = (
      f"New Cloud Storage Event Received:\n"
      f"- Event Type : {decoded_event['event_type']}\n"
      f"- Bucket     : {decoded_event['bucket']}\n"
      f"- Object Path: {decoded_event['object_name']}\n"
      f"- File Size  : {decoded_event['size_bytes']} bytes\n\n"
      f"Please process this upload, record the audit entry, and summarize status."
  )

  print("\n[Step 4/5] Agent Ingestion & Tool Execution:")
  print(f"  Prompt to Agent:\n  '''\n{event_prompt}\n  '''")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=event_prompt)]
  )

  try:
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
      # Inspect tool calls
      calls = event.get_function_calls()
      if calls:
        for call in calls:
          print(f"  🛠️ [Ambient Tool Call] {call.name}({call.args})")

      # Inspect tool responses
      responses = event.get_function_responses()
      if responses:
        for resp in responses:
          print(f"  📥 [Tool Response] {resp.response}")

      # Determine if response is final
      is_final = getattr(event, "is_final_response", False)
      if callable(is_final):
        is_final = is_final()

      if is_final and event.content and event.content.parts:
        final_text = event.content.parts[0].text
        print(f"\n🤖 [Ambient Agent Report]:\n{final_text}")

    # --------------------------------------------------------------------------
    # Step 5: HTTP 200 Acknowledgment
    # --------------------------------------------------------------------------
    print("\n[Step 5/5] Message Acknowledgment:")
    print("  ✅ HTTP 200 OK: Event acknowledged and successfully processed.")
    print("=" * 75)

  except Exception as e:
    print(f"\nℹ️ Live model turn skipped or offline: {e}")
    print("  Demonstrating simulated tool execution and event audit completion:")
    
    # Offline pedagogical fallback:
    audit_res = record_event_audit(
        event_type=decoded_event["event_type"],
        resource_id=f"gs://{decoded_event['bucket']}/{decoded_event['object_name']}",
        status="PROCESSED",
    )
    print(f"  📥 [Offline Simulated Audit Result]: {audit_res}")
    print("\n🤖 [Offline Ambient Report]:")
    print(
        f"  Successfully processed cloud event '{decoded_event['event_type']}'.\n"
        f"  Resource gs://{decoded_event['bucket']}/{decoded_event['object_name']} "
        f"({decoded_event['size_bytes']} bytes) verified and logged under {audit_res['audit_id']}."
    )
    print("\n[Step 5/5] Message Acknowledgment:")
    print("  ✅ HTTP 200 OK: Message acknowledged and removed from Pub/Sub queue.")
    print("=" * 75)


if __name__ == "__main__":
  asyncio.run(main())
