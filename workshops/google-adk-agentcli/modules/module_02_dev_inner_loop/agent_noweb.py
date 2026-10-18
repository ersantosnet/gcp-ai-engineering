"""Module 02: Dev Inner Loop - Standalone Terminal Runner.

Simulates running the tax audit agent from terminal, showcasing tool
parameter parsing, session state mutation, and resilient offline fallback.

Usage:
------
    uv run python agent_noweb.py
"""

import asyncio
try:
  from dotenv import load_dotenv
  load_dotenv()
except ImportError:
  pass

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent, calculate_jurisdiction_tax


class MockToolContext:
  """Simulates ToolContext for offline pedagogical fallbacks."""
  def __init__(self):
    self.state = {}
    self.user_id = "test_developer"


async def main():
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print("=" * 70)
  print("🚀 Google Agents CLI Workshop: Module 02 - Dev Inner Loop")
  print("=" * 70)

  session_id = "dev-loop-session-42"
  user_id = "developer_alice"
  app_name = "tax_audit_app"

  session_service = InMemorySessionService()
  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name=app_name
  )

  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=app_name,
  )

  prompt = "Please calculate sales tax for a $250.00 purchase in Miami, FL."
  print(f"\n👤 User Prompt: '{prompt}'\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=prompt)]
  )

  try:
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=content
    ):
      calls = event.get_function_calls()
      if calls:
        for call in calls:
          print(f"  🛠️ [Tool Call] {call.name}({call.args})")

      responses = event.get_function_responses()
      if responses:
        for resp in responses:
          print(f"  📥 [Tool Response]: {resp.response}")

      is_final = getattr(event, "is_final_response", False)
      if callable(is_final):
        is_final = is_final()

      if is_final and event.content and event.content.parts:
        print(f"\n🤖 Tax Agent Receipt:\n{event.content.parts[0].text}")

    print("\n" + "=" * 70)
    print("✅ Inner Dev Loop Execution Completed.")
    print("=" * 70)

  except Exception as e:
    print(f"\nℹ️ Live model turn skipped or offline: {e}")
    print("  Executing tool directly with MockToolContext to show state mutation:")
    
    # Offline pedagogical fallback:
    mock_ctx = MockToolContext()
    res = calculate_jurisdiction_tax(amount=250.00, city="Miami", state="FL", tool_context=mock_ctx)
    
    print("\n  📥 [Calculated Output]:")
    print(f"     Jurisdiction : {res['city']}, {res['state']}")
    print(f"     Tax Rate     : {res['rate_pct']}%")
    print(f"     Pretax Total : ${res['pretax_amount_usd']:.2f}")
    print(f"     Tax Due      : ${res['tax_usd']:.2f}")
    print(f"     Grand Total  : ${res['total_transaction_usd']:.2f}")
    print(f"     Session State: cumulative_tax=${mock_ctx.state['session_cumulative_tax']:.2f}")

    print("\n🤖 [Simulated Agent Report]:")
    print(
        f"  Sales tax receipt for Miami, FL:\n"
        f"  - Subtotal: ${res['pretax_amount_usd']:.2f}\n"
        f"  - Tax (7.0%): ${res['tax_usd']:.2f}\n"
        f"  - Total: ${res['total_transaction_usd']:.2f}\n"
        f"  State has been updated with cumulative total."
    )
    print("=" * 70)


if __name__ == "__main__":
  asyncio.run(main())
