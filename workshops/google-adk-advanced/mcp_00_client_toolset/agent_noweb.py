"""Lesson: Model Context Protocol (MCP) Client - Standalone Runner.

Executes the MCP client agent offline without a web browser.
Demonstrates:
1. Connecting to the stdio MCP server subprocess.
2. Capability discovery and tool listing via MCP handshake.
3. Model function calling directed to the external MCP tool.
4. Parsing and printing the final calculation response.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

from agent import root_agent


async def main():
  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name="mcp_client_workshop",
  )

  user_id = "test-investor"
  session_id = "session-mcp-01"

  # Initialize session
  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name="mcp_client_workshop"
  )

  print("=" * 70)
  print("🔌 ADK Model Context Protocol (MCP) Client Workshop")
  print("=" * 70)

  user_prompt = (
      "If I invest $15,000 at an annual interest rate of 6.5% for 4 years, "
      "what will my total balance and interest earned be?"
  )

  print(f"\n👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  async for event in runner.run_async(
      user_id=user_id, session_id=session_id, new_message=content
  ):
    # Log intermediate tool calls
    calls = event.get_function_calls()
    if calls:
      for call in calls:
        print(
            f"  🛠️ [MCP Tool Call] Invoking external MCP tool '{call.name}'"
            f" with args: {call.args}"
        )
    responses = event.get_function_responses()
    if responses:
      for resp in responses:
        print(f"  📥 [MCP Tool Response] Received: {resp.response}")

    # Display final agent answer
    if event.is_final_response() and event.content and event.content.parts:
      print(f"\n🤖 Financial Advisor:\n{event.content.parts[0].text}")

  print("\n" + "=" * 70)
  print("✅ MCP Client invocation complete.")


if __name__ == "__main__":
  asyncio.run(main())
