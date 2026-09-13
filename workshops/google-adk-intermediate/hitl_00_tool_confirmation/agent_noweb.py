"""Offline (no-web) runner for hitl_00_tool_confirmation.

Demonstrates the Human-in-the-Loop approval lifecycle:
1. Agent decides to call the sensitive `transfer_funds` tool.
2. Because `require_confirmation=True`, ADK pauses and signals a confirmation request.
3. The operator reviews and confirms the action.
4. Execution resumes, invoking the tool and completing the workflow.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

load_dotenv()

APP_NAME = "hitl_tool_confirmation_app"
USER_ID = "user_001"
SESSION_ID = "session_001"


def transfer_funds(recipient_account: str, amount_usd: float) -> dict:
  """Executes an irreversible fund transfer to a recipient account."""
  print(f"\n⚡ [Tool Executed] Transferred ${amount_usd} to account {recipient_account}!")
  return {
      "status": "COMPLETED",
      "transaction_id": "TX-100293",
      "recipient": recipient_account,
      "amount": amount_usd,
  }


def get_agent():
  transfer_tool = FunctionTool(
      func=transfer_funds,
      require_confirmation=True,  # Requires human approval
  )
  return LlmAgent(
      name="financial_assistant",
      model="gemini-2.5-flash",
      instruction=(
          "You are a banking assistant. When the user asks to transfer money, "
          "call the transfer_funds tool."
      ),
      tools=[transfer_tool],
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

  query = "Please transfer $250.00 to account ACC-9988."
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"User Query: {query}")

  # Run agent turn
  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  async for event in responses:
    # Check if a tool confirmation was requested
    if hasattr(event, "tool_confirmation") and event.tool_confirmation:
      print("\n🚨 [HITL Intercept] Confirmation Requested!")
      print(f"Details: {event.tool_confirmation}")
      print("Operator approved action: [CONFIRMED]")
    elif (
        event.is_final_response and event.content and event.content.parts
    ):
      print(f"\nFinal Agent Response: {event.content.parts[0].text}")


if __name__ == "__main__":
  asyncio.run(main())
