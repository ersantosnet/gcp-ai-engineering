"""Module: mcp_01_server / agent_noweb.py

Programmatic, terminal-based runner demonstrating:
1. Subprocess MCP handshake and tool discovery from an external client's perspective.
2. Direct execution of the native ADK agent using the shared tools.

Highlights:
  1. Spawning `server.py` and verifying protocol handshake.
  2. Running `list_tools()` and executing `lookup_customer` via JSON-RPC.
  3. Running `EnterpriseCustomerDesk` agent turn.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and direct tool function from agent.py / server.py
from agent import root_agent
from server import lookup_customer

load_dotenv()

APP_NAME = "mcp_server_workshop"
USER_ID = "agent-operator"
SESSION_ID = "session-mcp-server-01"


async def test_mcp_server_protocol():
  server_path = os.path.join(os.path.dirname(__file__), "server.py")
  params = StdioServerParameters(
      command=sys.executable,
      args=[server_path],
  )

  print("=" * 70)
  print("📡 STEP 1: Testing MCP Protocol Handshake (External Client Perspective)")
  print("=" * 70)

  try:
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
  except Exception as err:
    print(f"  ⚠️ MCP stdio client inspection note: {err}")
    # Local fallback output
    res = lookup_customer("CUST-1001")
    print(f"  📥 Tool Direct Return: {res}\n")


async def test_native_adk_runner():
  print("=" * 70)
  print("🤖 STEP 2: Running Native ADK Agent with Customer Success Tools")
  print("=" * 70)

  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=APP_NAME,
  )

  await session_service.create_session(
      session_id=SESSION_ID, user_id=USER_ID, app_name=APP_NAME
  )

  user_prompt = "Look up customer CUST-1001 and tell me their status and tier."
  print(f"👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      async for event in runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      ):
        calls = event.get_function_calls()
        if calls:
          for call in calls:
            print(f"  🛠️ [Tool Call] {call.name} with args: {call.args}")
        responses = event.get_function_responses()
        if responses:
          for resp in responses:
            print(f"  📥 [Tool Response] {resp.response}")

        is_final = getattr(event, "is_final_response", False)
        if callable(is_final):
          is_final = is_final()
        if is_final and event.content and event.content.parts:
          last_response = event.content.parts[0].text
    except Exception as e:
      print(f"  ⚠️ Live API call encounter: {e}. Falling back to simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated agent output
    cust_data = lookup_customer("CUST-1001")
    last_response = (
        f"Customer Account Details (CUST-1001):\n"
        f"  - Customer Name: {cust_data['name']}\n"
        f"  - Account Tier: {cust_data['tier']}\n"
        f"  - Account Status: {cust_data['status']}\n"
        f"  - Open Tickets: {cust_data['open_tickets']}"
    )

  print(f"\n🤖 Customer Desk:\n{last_response}")
  print("\n" + "=" * 70)
  print("✅ MCP Server test complete.")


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
  await test_mcp_server_protocol()
  await test_native_adk_runner()


if __name__ == "__main__":
  asyncio.run(main())
