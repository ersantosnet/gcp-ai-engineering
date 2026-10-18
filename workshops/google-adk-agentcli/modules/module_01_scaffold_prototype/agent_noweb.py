"""Module 01: Spec & Scaffolding - Standalone Terminal Runner.

Demonstrates running the scaffolded prototype invoice auditor agent in a
standalone terminal script with offline simulation fallback.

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

from agent import root_agent, lookup_purchase_order, calculate_discrepancy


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
  print("🚀 Google Agents CLI Workshop: Module 01 - Prototype Scaffolding")
  print("=" * 70)

  session_id = "invoice-prototype-session"
  user_id = "finance_analyst"
  app_name = "invoice_auditor_app"

  session_service = InMemorySessionService()
  await session_service.create_session(
      session_id=session_id, user_id=user_id, app_name=app_name
  )

  runner = Runner(
      agent=root_agent,
      session_service=session_service,
      app_name=app_name,
  )

  prompt = (
      "Please audit vendor invoice #INV-2026-99 for Acme Cloud Logistics. "
      "Billed amount is $4,850.00 against PO-9941."
  )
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
        print(f"\n🤖 Invoice Auditor Report:\n{event.content.parts[0].text}")

    print("\n" + "=" * 70)
    print("✅ Prototype Execution Completed Successfully.")
    print("=" * 70)

  except Exception as e:
    print(f"\nℹ️ Live model turn skipped or offline: {e}")
    print("  Executing prototype tools directly to demonstrate audit logic:")
    
    # Offline pedagogical fallback:
    po_res = lookup_purchase_order("PO-9941")
    print(f"  📥 [PO Lookup]: Vendor={po_res['vendor']}, Authorized=${po_res['authorized_amount']}")
    
    disc_res = calculate_discrepancy(billed_amount=4850.00, authorized_amount=po_res["authorized_amount"])
    print(f"  📥 [Discrepancy Analysis]: Variance=${disc_res['variance_usd']} ({disc_res['variance_pct']}%) -> Status: {disc_res['audit_status']}")
    
    print("\n🤖 [Simulated Report]:")
    print(f"  Invoice #INV-2026-99 for {po_res['vendor']} was audited against {po_res['po_number']}.")
    print(f"  Billed amount ($4,850.00) exceeds authorized amount ($4,200.00) by ${disc_res['variance_usd']} (+{disc_res['variance_pct']}%).")
    print(f"  Outcome: {disc_res['audit_status']} (Threshold: >$500). Escalated to Finance Team.")
    print("=" * 70)


if __name__ == "__main__":
  asyncio.run(main())
