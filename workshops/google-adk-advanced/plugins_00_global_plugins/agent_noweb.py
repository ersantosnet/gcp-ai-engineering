"""Module: plugins_00_global_plugins / agent_noweb.py

Demonstrates executing an ADK `App` configured with `TelemetryAuditPlugin(BasePlugin)`,
`GlobalInstructionPlugin`, `ContextFilterPlugin`, and `SaveFilesAsArtifactsPlugin`.
"""

import asyncio
from pathlib import Path
import sys
from dotenv import load_dotenv

from google.adk.artifacts.in_memory_artifact_service import InMemoryArtifactService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
SHARED_DIR = LESSON_DIR.parent.parent / "google-adk-shared"
if str(SHARED_DIR) not in sys.path:
  sys.path.insert(0, str(SHARED_DIR))

from offline_llm import configure_adk_execution
from agent import app, root_agent, telemetry_plugin

load_dotenv()

USER_ID = "finops_lead"
SESSION_ID = "session_plugins_01"


async def main(query: str = "Check the FinOps budget status for payment-gateway."):
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("🔌 Running plugins_00_global_plugins (BasePlugin & Built-in App Plugins)")
  print(f"   Registered Plugins: {[p.name for p in app.plugins]}")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  artifact_service = InMemoryArtifactService()
  await session_service.create_session(
      app_name=app.name, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app=app,
      session_service=session_service,
      artifact_service=artifact_service,
  )

  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
  final_reply = ""
  async for event in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  ):
    if event.content and event.content.parts and event.content.parts[0].text:
      final_reply = event.content.parts[0].text

  print(f"\n🤖 FinOps Agent Response:\n{final_reply}")
  print(
      f"\n📊 TelemetryAuditPlugin Summary: model_calls={telemetry_plugin.model_calls}, "
      f"tool_calls={telemetry_plugin.tool_calls}, total_tokens={telemetry_plugin.total_tokens}"
  )
  assert telemetry_plugin.model_calls >= 1
  assert "lookup_service_budget" in telemetry_plugin.tool_calls
  return final_reply


if __name__ == "__main__":
  asyncio.run(main())
