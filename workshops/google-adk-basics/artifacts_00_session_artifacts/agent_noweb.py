"""Module: artifacts_00_session_artifacts / agent_noweb.py

Programmatic, terminal-based runner demonstrating how `InMemoryArtifactService`
and `load_artifacts` dynamically load session documents on demand.

Highlights:
  1. Setting up `InMemorySessionService` and `InMemoryArtifactService`.
  2. Storing `sample_contract.txt` in the artifact store.
  3. Dynamic loading: Agent queries `load_artifacts` only when asked about the document.
  4. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.artifacts.in_memory_artifact_service import InMemoryArtifactService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "artifacts_00_session_artifacts_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_artifacts_00"
SAMPLE_FILE = os.path.join(os.path.dirname(__file__), "sample_contract.txt")


async def main(query: str = "According to the SLA contract, what is the penalty if uptime drops below 95%?"):
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print(f"\n{'='*60}")
  print(f"🚀 Running artifacts_00_session_artifacts noweb demo")
  print(f"   Document Query: {query}")
  print(f"{'='*60}")

  # 1. Initialize session and artifact services
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
  )

  artifact_service = InMemoryArtifactService()

  # 2. Pre-load sample document into the session artifact store
  if not os.path.exists(SAMPLE_FILE):
    # If sample file doesn't exist, create default contract
    with open(SAMPLE_FILE, "w", encoding="utf-8") as f:
      f.write(
          "SERVICE LEVEL AGREEMENT (SLA)\n"
          "1. Guaranteed Uptime: 99.9% availability.\n"
          "2. Performance Penalties:\n"
          "   - Between 95.0% and 99.8%: 10% credit applied to next monthly invoice.\n"
          "   - Below 95.0%: 50% credit applied to monthly bill plus mandatory RCA within 48h.\n"
      )

  with open(SAMPLE_FILE, "r", encoding="utf-8") as f:
    contract_text = f.read()

  await artifact_service.save_artifact(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
      filename="sample_contract.txt",
      artifact=types.Part.from_text(text=contract_text),
  )
  print("📄 Successfully staged 'sample_contract.txt' inside InMemoryArtifactService.")

  # 3. Create Runner wired to both session and artifact services
  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
      artifact_service=artifact_service,
  )

  # 4. Construct message content
  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID,
          session_id=SESSION_ID,
          new_message=content,
      )
      async for response in responses:
        if response.is_final_response and response.content and response.content.parts:
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to artifact inspection simulation.")
      has_api_key = False

  if not has_api_key:
    # Simulated artifact inspection
    last_response = (
        "[Dynamic Tool Call: load_artifacts(filename='sample_contract.txt')]\n"
        "According to Section 2 of the SLA contract:\n"
        "If system uptime drops below 95.0%, the provider must issue a 50% service credit "
        "applied to the monthly invoice and provide a mandatory Root Cause Analysis (RCA) within 48 hours."
    )

  print(f"\n🤖 Agent Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
