"""Offline (no-web) runner for hitl_01_payload_confirmation.

Demonstrates the two-stage payload confirmation flow:
1. Tool requests confirmation with a required payload schema (e.g. `{"pin": ""}`).
2. In the terminal runner, the user response supplies the payload.
3. The tool validates the payload upon execution resumption.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai import types

load_dotenv()

APP_NAME = "hitl_payload_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def execute_wire_transfer(
    amount: float, recipient: str, tool_context: ToolContext
) -> dict:
  confirmation = tool_context.tool_confirmation
  if not confirmation:
    tool_context.request_confirmation(
        hint=f"Confirm transfer of ${amount:.2f} to {recipient} with your PIN.",
        payload={"pin": ""},
    )
    return {"status": "PENDING_CONFIRMATION"}

  user_payload = confirmation.payload or {}
  pin = str(user_payload.get("pin", ""))
  if pin == "1234":
    return {"status": "SUCCESS", "reference_id": "WIRE-99281", "amount": amount}
  return {"status": "REJECTED", "reason": "Invalid PIN"}


def get_agent():
  return LlmAgent(
      name="treasury_agent",
      model="gemini-2.5-flash",
      instruction="Help the user initiate wire transfers using execute_wire_transfer.",
      tools=[execute_wire_transfer],
  )


async def main():
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = "Wire $5000 to account ACCT-CORP-4421."
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"User Request: {query}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  async for event in responses:
    if hasattr(event, "tool_confirmation") and event.tool_confirmation:
      print("\n[HITL Stage 1] Confirmation Intercept Triggered!")
      print(f"Hint from tool: {event.tool_confirmation.hint}")
      print(f"Payload schema requested: {event.tool_confirmation.payload}")
    elif event.is_final_response and event.content and event.content.parts:
      print(f"\nAgent Final Output:\n{event.content.parts[0].text}")


if __name__ == "__main__":
  asyncio.run(main())
