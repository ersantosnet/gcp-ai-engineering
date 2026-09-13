"""Lesson: Ambient Agents in ADK - Standalone Runner.

Simulates the lifecycle of an ambient event trigger:
1. Inbound Pub/Sub message with Base64 encoded payload.
2. Automatic session UUID generation.
3. Agent processing and tool execution for audit logging.
4. HTTP 200 acknowledgment simulation.
"""

import asyncio
import json
import uuid
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

from agent import root_agent
from simulate_event import create_pubsub_push_payload, decode_pubsub_payload


async def main():
  print("=" * 70)
  print("⚡ ADK Ambient Agents: Background Event Trigger Simulation")
  print("=" * 70)

  # 1. Prepare simulated cloud event
  event_data = {
      "bucket": "customer-billing-uploads-prod",
      "object_name": "batches/2026-09-13/settlement_run_01.csv",
      "size_bytes": 4820100,
      "event_type": "google.storage.object.finalize",
  }

  pubsub_payload = create_pubsub_push_payload(event_data)
  print("  📬 Received Push Payload from Cloud Pub/Sub.")

  # 2. Decode payload (mirrors ADK api_server automatic decoding)
  decoded_event = decode_pubsub_payload(pubsub_payload)
  print(f"  🔓 Decoded Payload: {decoded_event}")

  # 3. Instantiate a fresh Session UUID per event (as done by api_server)
  session_id = f"ambient-evt-{uuid.uuid4().hex[:8]}"
  user_id = "ambient-eventarc-service-account"
  app_name = "ambient_agent_workshop"

  session_service = InMemorySessionService()
  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name=app_name
  )

  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=app_name,
  )

  event_prompt = (
      f"New Cloud Event Received:\n"
      f"Type: {decoded_event['event_type']}\n"
      f"Bucket: {decoded_event['bucket']}\n"
      f"Object: {decoded_event['object_name']}\n"
      f"Size: {decoded_event['size_bytes']} bytes"
  )

  print(f"\n👤 Event Ingestion Prompt:\n{event_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=event_prompt)]
  )

  try:
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
      calls = event.get_function_calls()
      if calls:
        for call in calls:
          print(f"  🛠️ [Ambient Tool Call] {call.name} with args: {call.args}")
      responses = event.get_function_responses()
      if responses:
        for resp in responses:
          print(f"  📥 [Audit Confirmed] {resp.response}")

      if event.is_final_response() and event.content and event.content.parts:
        print(f"\n🤖 Ambient Processor Report:\n{event.content.parts[0].text}")

    print("\n" + "=" * 70)
    print("✅ HTTP 200 OK: Event acknowledged and processed successfully.")

  except Exception as e:
    print(f"\nℹ️ Note: Live LLM turn requires active credentials: {e}")
    print("  Event payload decoding and session instantiation verified.")


if __name__ == "__main__":
  asyncio.run(main())
