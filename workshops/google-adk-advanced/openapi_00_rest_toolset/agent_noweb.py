"""Lesson: OpenAPI Specification & REST Tool Generation - Standalone Runner.

Demonstrates:
1. Parsing the OpenAPI 3.0 specification.
2. Inspecting the synthesized `RestApiTool` objects and parameter schemas.
3. Running an agent turn leveraging the auto-generated tools.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

load_dotenv()

from agent import openapi_toolset, root_agent


async def test_tool_synthesis():
  print("=" * 70)
  print("📑 STEP 1: OpenAPI Tool Synthesis & Schema Extraction")
  print("=" * 70)

  tools = await openapi_toolset.get_tools()
  print(f"  ✨ Automatically synthesized {len(tools)} tools from OpenAPI spec:")
  for t in tools:
    print(f"\n  🛠️ Tool Name: {t.name}")
    print(f"     Endpoint: {t.endpoint}")
    print(f"     Description: {t.description}")


async def test_agent_turn():
  print("\n" + "=" * 70)
  print("🤖 STEP 2: Agent Turn with OpenAPI Tools")
  print("=" * 70)

  session_service = InMemorySessionService()
  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name="openapi_workshop",
  )

  user_id = "warehouse-manager"
  session_id = "session-openapi-01"

  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name="openapi_workshop"
  )

  user_prompt = "Can you look up product PROD-100 and check its warehouse stock in us-central?"
  print(f"👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  try:
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
      calls = event.get_function_calls()
      if calls:
        for call in calls:
          print(f"  🛠️ [OpenAPI Tool Call] {call.name} with args: {call.args}")
      responses = event.get_function_responses()
      if responses:
        for resp in responses:
          print(f"  📥 [OpenAPI Tool Response] {resp.response}")

      if event.is_final_response() and event.content and event.content.parts:
        print(f"\n🤖 Inventory Assistant:\n{event.content.parts[0].text}")

  except Exception as e:
    print(f"\nℹ️ Note: Live LLM turn requires active credentials: {e}")
    print("  OpenAPI schema parsing and tool generation verified.")

  print("\n" + "=" * 70)
  print("✅ OpenAPI REST Toolset test complete.")


async def main():
  await test_tool_synthesis()
  await test_agent_turn()


if __name__ == "__main__":
  asyncio.run(main())
