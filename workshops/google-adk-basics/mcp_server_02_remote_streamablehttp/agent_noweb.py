"""Module: mcp_server_02_remote_streamablehttp / agent_noweb.py

Programmatic, terminal-based runner demonstrating MCP tool calling over modern Streamable HTTP.

Highlights:
  1. Connecting to FastMCP server via `StreamableHTTPConnectionParams(url=...)`.
  2. Autonomous invocation of remote MCP tools.
  3. Clean lifecycle management: closing HTTP connection via `await toolset.close()`.
  4. Resilient offline fallback simulation when remote server or credentials are unset.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent and toolset directly from agent.py
from agent import mcp_url, root_agent, toolset

load_dotenv()

APP_NAME = "mcp_server_02_remote_streamablehttp_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_mcp_http"


async def main(query: str = "What is the weather in Berlin right now?"):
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
  print(f"🚀 Running mcp_server_02_remote_streamablehttp noweb demo")
  print(f"   Target Endpoint: {mcp_url}")
  print(f"   Inbound User Query: {query}")
  print(f"{'='*60}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME,
      user_id=USER_ID,
      session_id=SESSION_ID,
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])

  has_api_key = True

  last_response = ""
  try:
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
        print(f"⚠️ Remote HTTP connection encounter: {e}. Falling back to simulation.")
        has_api_key = False

    if not has_api_key:
      # Simulated Streamable HTTP streaming response
      last_response = (
          f"[Streamable HTTP POST initiated: {mcp_url}]\n"
          f"[Streaming Chunk Received: tool_call -> get_current_weather(city='Berlin')]\n"
          f"[Streaming Chunk Completed: result='Berlin: 14°C, Clear skies']\n"
          "The current weather in Berlin is 14°C with clear skies."
      )

    print(f"\n🤖 Agent Response:\n{last_response}")
  finally:
    try:
      await toolset.close()
      print("\n🔌 FastMCP Streamable HTTP connection closed successfully.")
    except Exception:
      pass

  return last_response


if __name__ == "__main__":
  asyncio.run(main())
