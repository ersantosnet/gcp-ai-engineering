"""Lesson: Creating an MCP Server in Google ADK - Standalone Client Tester.

Demonstrates:
1. Spawning the MCP server (`server.py`) as a subprocess.
2. Conducting an MCP client handshake over standard I/O.
3. Discovering available tools via `list_tools()`.
4. Invoking tools remotely via JSON-RPC `call_tool()`.
5. Running the native ADK agent turn with the same tool logic.
"""

import asyncio
import os
import sys
from dotenv import load_dotenv
from google.adk.dependencies._mcp import ClientSession, StdioServerParameters, stdio_client
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

from agent import root_agent


async def test_mcp_server_protocol():
  server_path = os.path.join(os.path.dirname(__file__), "server.py")
  params = StdioServerParameters(
      command=sys.executable,
      args=[server_path],
  )

  print("=" * 70)
  print("📡 STEP 1: Testing MCP Protocol Handshake (External Client Perspective)")
  print("=" * 70)

  async with stdio_client(params) as (read_stream, write_stream):
    async with ClientSession(read_stream, write_stream) as session:
      # Handshake initialization
      await session.initialize()
      print("  🤝 Connected & Initialized MCP Session successfully!")

      # List tools
      tools_result = await session.list_tools()
      print(f"  🔍 Discovered {len(tools_result.tools)} tools on MCP Server:")
      for t in tools_result.tools:
        print(f"     - {t.name}: {t.description}")

      # Execute a tool via MCP JSON-RPC
      print("\n  ⚡ Invoking 'lookup_customer' for 'CUST-1001' via MCP JSON-RPC...")
      call_result = await session.call_tool(
          "lookup_customer", arguments={"customer_id": "CUST-1001"}
      )
      print(f"  📥 Result from MCP Server: {call_result.content[0].text}\n")


async def test_native_adk_runner():
  print("=" * 70)
  print("🤖 STEP 2: Running Native ADK Agent with Customer Success Tools")
  print("=" * 70)

  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name="mcp_server_workshop",
  )

  user_id = "agent-operator"
  session_id = "session-mcp-server-01"

  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name="mcp_server_workshop"
  )

  user_prompt = "Look up customer CUST-1001 and tell me their status and tier."
  print(f"👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  async for event in runner.run_async(
      user_id=user_id, session_id=session_id, new_message=content
  ):
    calls = event.get_function_calls()
    if calls:
      for call in calls:
        print(
            f"  🛠️ [Tool Call] {call.name} with args: {call.args}"
        )
    responses = event.get_function_responses()
    if responses:
      for resp in responses:
        print(f"  📥 [Tool Response] {resp.response}")

    if event.is_final_response() and event.content and event.content.parts:
      print(f"\n🤖 Customer Desk:\n{event.content.parts[0].text}")

  print("\n" + "=" * 70)
  print("✅ MCP Server test complete.")


async def main():
  await test_mcp_server_protocol()
  # Only run native LLM turn if credentials are available
  try:
    await test_native_adk_runner()
  except Exception as e:
    print(
        f"\nℹ️ Note: Native LLM turn skipped or requires reauthentication: {e}"
    )


if __name__ == "__main__":
  asyncio.run(main())
