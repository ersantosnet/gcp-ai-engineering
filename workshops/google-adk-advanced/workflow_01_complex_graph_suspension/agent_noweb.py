# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Module: workflow_01_complex_graph_suspension / agent_noweb.py

Programmatic, terminal-based runner demonstrating:
1. Executing a graph workflow that routes down the `BUG` branch.
2. Intercepting workflow suspension when `bug_handler` yields `RequestInput`.
3. Resuming execution at the suspended node via `ResumabilityConfig` and `adk_request_input` response.
4. Deterministic offline execution with `--offline` (`ScriptedLlm(BaseLlm)`).
"""

import asyncio
from pathlib import Path
import sys
from dotenv import load_dotenv

from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow.utils._workflow_hitl_utils import (
    REQUEST_INPUT_FUNCTION_CALL_NAME,
    create_request_input_response,
)
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
SHARED_DIR = LESSON_DIR.parent.parent / "google-adk-shared"
if str(SHARED_DIR) not in sys.path:
  sys.path.insert(0, str(SHARED_DIR))

from offline_llm import configure_adk_execution
from agent import root_agent

load_dotenv()

APP_NAME = "workflow_suspension_workshop"
USER_ID = "ops-commander"
SESSION_ID = "session-workflow-suspension-01"


def _has_request_input_function_call(event) -> bool:
  return any(
      fc.name == REQUEST_INPUT_FUNCTION_CALL_NAME
      for fc in event.get_function_calls()
  )


async def main():
  print(f"\n{'='*70}")
  print("🌿 ADK Advanced Graph Workflows: RequestInput & Node Suspension")
  print(f"{'='*70}")

  configure_adk_execution(root_agent, LESSON_DIR)

  session_service = InMemorySessionService()
  app = App(
      name=APP_NAME,
      root_agent=root_agent,
      resumability_config=ResumabilityConfig(is_resumable=True),
  )
  runner = Runner(
      app=app,
      session_service=session_service,
  )

  await session_service.create_session(
      session_id=SESSION_ID,
      user_id=USER_ID,
      app_name=APP_NAME,
  )

  # Turn 1: Trigger bug report that leads to suspension
  user_prompt = "There is a critical memory leak BUG in production payment service!"
  print(f"\n👤 User: {user_prompt}\n")

  content = types.Content(
      role="user", parts=[types.Part.from_text(text=user_prompt)]
  )

  suspended_invocation_id = None
  async for event in runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  ):
    if _has_request_input_function_call(event):
      suspended_invocation_id = event.invocation_id
      print("  ⏸️ [WORKFLOW SUSPENDED] Node requested human operator input.")
      for fc in event.get_function_calls():
        print(f"     Interrupt ID: {fc.id} | Message: {fc.args.get('message')}")

    is_final = getattr(event, "is_final_response", False)
    if callable(is_final):
      is_final = is_final()
    if is_final and event.content and event.content.parts and event.content.parts[0].text:
      print(f"  📢 Node Output: {event.content.parts[0].text}")

  # Turn 2: Resume the suspended workflow with operator approval
  if suspended_invocation_id:
    print("\n" + "-" * 70)
    operator_response = "YES, deploy hotfix immediately"
    print(f"👤 Operator Action: Submitting approval: '{operator_response}'")
    print("-" * 70)

    resume_content = types.Content(
        role="user",
        parts=[
            create_request_input_response(
                "bug_approval", {"result": operator_response}
            )
        ],
    )

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        invocation_id=suspended_invocation_id,
        new_message=resume_content,
    ):
      if event.content and event.content.parts and event.content.parts[0].text:
        print(f"\n📢 Final Workflow Output:\n{event.content.parts[0].text}")

  print("\n" + "=" * 70)
  print("✅ Complex Graph Suspension test complete.")


if __name__ == "__main__":
  asyncio.run(main())
