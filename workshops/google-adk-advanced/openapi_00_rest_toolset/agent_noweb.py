"""Module: openapi_00_rest_toolset / agent_noweb.py

Programmatic, terminal-based runner demonstrating:
1. Parsing an OpenAPI 3.0 specification file.
2. Inspecting synthesized `RestApiTool` endpoints and parameters.
3. Executing an agent turn calling the synthesized REST tools.
4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import openapi_toolset and root_agent directly from agent.py
from agent import openapi_toolset, root_agent

load_dotenv()

APP_NAME = "openapi_workshop"
USER_ID = "warehouse-manager"
SESSION_ID = "session-openapi-01"


async def test_tool_synthesis():
  print("=" * 70)
  print("📑 STEP 1: OpenAPI Tool Synthesis & Schema Extraction")
  print("=" * 70)

  tools = await openapi_toolset.get_tools()
  print(f"  ✨ Automatically synthesized {len(tools)} tools from OpenAPI spec:")
  for t in tools:
    endpoint = getattr(t, "endpoint", "N/A")
    print(f"\n  🛠️ Tool Name: {t.name}")
    print(f"     Endpoint: {endpoint}")
    print(f"     Description: {t.description}")


async def test_agent_turn():
  print("\n" + "=" * 70)
  print("🤖 STEP 2: Agent Turn with OpenAPI Tools")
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

  user_prompt = "Can you look up product PROD-100 and check its warehouse stock in us-central?"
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
            print(f"  🛠️ [OpenAPI Tool Call] {call.name} with args: {call.args}")
        responses = event.get_function_responses()
        if responses:
          for resp in responses:
            print(f"  📥 [OpenAPI Tool Response] {resp.response}")

        is_final = getattr(event, "is_final_response", False)
        if callable(is_final):
          is_final = is_final()
        if is_final and event.content and event.content.parts:
          last_response = event.content.parts[0].text
    except Exception as e:
      print(f"  ⚠️ Live API encounter: {e}. Falling back to OpenAPI tool simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated OpenAPI tool calls
    print("  🛠️ [OpenAPI Tool Call] getProductCatalogItem with args: {'productId': 'PROD-100'}")
    print("  📥 [OpenAPI Tool Response] Received: {'id': 'PROD-100', 'name': 'Enterprise NVMe SSD 4TB', 'price_usd': 389.99}")
    print("  🛠️ [OpenAPI Tool Call] checkWarehouseStock with args: {'productId': 'PROD-100', 'region': 'us-central'}")
    print("  📥 [OpenAPI Tool Response] Received: {'productId': 'PROD-100', 'region': 'us-central', 'in_stock': 142, 'status': 'AVAILABLE'}")
    last_response = (
        "Warehouse Inventory Report:\n"
        "  - Product: Enterprise NVMe SSD 4TB (ID: PROD-100)\n"
        "  - Unit Price: $389.99 USD\n"
        "  - Warehouse Region: us-central\n"
        "  - Available Stock: 142 units (Status: AVAILABLE)"
    )

  print(f"\n🤖 Inventory Assistant:\n{last_response}")
  print("\n" + "=" * 70)
  print("✅ OpenAPI REST Toolset test complete.")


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
  await test_tool_synthesis()
  await test_agent_turn()


if __name__ == "__main__":
  asyncio.run(main())
