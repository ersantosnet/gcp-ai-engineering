"""Module: parallel_agent_00_googlesearch_outputkey / agent_noweb.py

Programmatic, terminal-based runner demonstrating concurrent fan-out research
and fan-in synthesis using `ParallelAgent` and `SequentialAgent`.

Highlights:
  1. Setting up InMemorySessionService and Runner.
  2. Concurrent execution: `NaturalResourcesAgent` and `GDPPerCapitaResearchAgent` run in parallel.
  3. Inspecting state keys populated concurrently: `natural_resources_countries` and `gdp_growth_countries`.
  4. Synthesis: `MergerAgent` aggregates both state variables into the final response.
  5. Resilient offline fallback simulation when running without cloud credentials.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "parallel_agent_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_parallel_00"


async def main(region: str = "the Americas"):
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
  print(f"🚀 Running parallel_agent_00 noweb demo")
  print(f"   Target Region / Scope: {region}")
  print(f"{'='*60}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  query = f"Research natural resources and GDP for countries in {region}."
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"👤 User Query: {query}")

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for response in responses:
        if (
            response.is_final_response
            and response.content
            and response.content.parts
        ):
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to parallel simulation.")
      has_api_key = False

  if not has_api_key:
    # Concurrent fan-out state simulation
    session = await session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
    )
    if session:
      session.state["natural_resources_countries"] = (
          "1. United States: Massive fossil fuel, timber, and mineral reserves.\n"
          "2. Canada: Vast timber, crude petroleum, nickel, and freshwater resources.\n"
          "3. Brazil: World leader in iron ore, agricultural biomass, and niobium."
      )
      session.state["gdp_growth_countries"] = (
          "1. United States: ~$85,000 GDP per capita.\n"
          "2. Canada: ~$55,000 GDP per capita.\n"
          "3. Uruguay: ~$23,000 GDP per capita."
      )

    last_response = (
        f"[ParallelAgent Fan-Out: Branch A (NaturalResources) & Branch B (GDP) executed concurrently]\n"
        f"[State written: natural_resources_countries, gdp_growth_countries]\n"
        f"[SequentialAgent Fan-In: MergerAgent synthesized aggregated brief]\n\n"
        f"### Executive Synthesis for {region}:\n"
        f"- **Resource & Wealth Correlation**: Both the United States and Canada rank at the top "
        f"of both lists, demonstrating mature industrial capability to transform raw natural wealth "
        f"into high per-capita GDP.\n"
        f"- **Developing Divergence**: Nations like Brazil hold immense natural reserves but remain "
        f"in the middle-income bracket, illustrating the crucial role of value-added secondary and "
        f"tertiary economic sectors."
    )

  print(f"\n🤖 Final Synthesized Output:\n{last_response}")

  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\n📦 Captured state keys from parallel execution: {list(session.state.keys()) if session else []}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
