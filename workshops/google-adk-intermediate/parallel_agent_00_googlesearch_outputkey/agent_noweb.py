"""Offline (no-web) runner for parallel_agent_00_googlesearch_outputkey.

Demonstrates ParallelAgent: concurrent execution of multiple research agents
followed by a MergerAgent inside a SequentialAgent.
"""

import asyncio
from dotenv import load_dotenv
from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import google_search
from google.genai import types

load_dotenv()

APP_NAME = "parallel_agent_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"


def get_agent():
  # Sub-agent 1: Researches natural resources in parallel
  natural_resource_agent = LlmAgent(
      name="NaturalResourcesAgent",
      model="gemini-2.5-flash",
      instruction=(
          "You are a research agent. List top countries rich in natural resources "
          "based on the input query. Use google_search to find facts. Summarize in 2 lines."
      ),
      tools=[google_search],
      output_key="natural_resources_countries",
  )

  # Sub-agent 2: Researches GDP per capita in parallel
  gdp_percapita_agent = LlmAgent(
      name="GDPPerCapitaResearchAgent",
      model="gemini-2.5-flash",
      instruction=(
          "You are a research agent. List top 5 countries with highest GDP per capita. "
          "Use google_search to find facts. Summarize in 2 lines."
      ),
      tools=[google_search],
      output_key="gdp_growth_countries",
  )

  # Parallel orchestrator: runs both agents concurrently
  parallel_agent = ParallelAgent(
      name="ParallelResearchAgent",
      description="Runs research sub-agents in parallel",
      sub_agents=[natural_resource_agent, gdp_percapita_agent],
  )

  # Synthesis agent: merges outputs from session.state
  merger_agent = LlmAgent(
      name="MergerAgent",
      model="gemini-2.5-flash",
      instruction="""You are a synthesis agent. Combine the two parallel research results:
- Natural Resources: {natural_resources_countries}
- GDP Data: {gdp_growth_countries}

Provide a concise, synthesized comparison highlighting any nations appearing in both lists.""",
  )

  # Full pipeline: Parallel research followed sequentially by synthesis
  root_pipeline = SequentialAgent(
      name="ResearchAndSynthesisPipeline",
      sub_agents=[parallel_agent, merger_agent],
  )
  return root_pipeline


async def main(region: str):
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  root_agent = get_agent()
  runner = Runner(
      app_name=APP_NAME, agent=root_agent, session_service=session_service
  )

  query = f"Research countries in {region}"
  content = types.Content(role="user", parts=[types.Part(text=query)])
  print(f"\nUser Query: {query}")

  responses = runner.run_async(
      user_id=USER_ID, session_id=SESSION_ID, new_message=content
  )

  last_response = ""
  async for response in responses:
    if (
        response.is_final_response
        and response.content
        and response.content.parts
    ):
      last_response = response.content.parts[0].text

  print(f"\nFinal Synthesized Output:\n{last_response}")

  session = await session_service.get_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )
  print(f"\nState keys captured from parallel execution: {list(session.state.keys())}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main("the Americas"))
