from google.adk.agents import LlmAgent # or import Agent 
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.genai import types
from google.adk.tools.mcp_tool import McpToolset, SseConnectionParams  #other option StreamableHTTPConnectionParams for MCP method
import asyncio
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "simple_agent_01_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"

# Step 1: get the agent
async def get_agent():
  """get the root agent."""
  # this function will be called once when the app is initialized
  # ADK will call this function to get the root agent

  toolset = McpToolset(
    connection_params=SseConnectionParams(
      url = "http://localhost:8000/sse" #use sse for sse method. THIS IS NOT BEING RECOMMENDED ANYMORE. ALWAYS USE STREAMABLE-HTTP INSTEAD!!!
    )
  )

  # create the agent
  root_agent = LlmAgent(
    name = "simple_agent",
    model = "gemini-2.5-flash",
    description="a simple agent that responds to user requests",
    instruction = "You are a helpful assistant.",
    tools = [toolset]
  )
  return root_agent, toolset

# Step 2: run the agent
async def main(query: str):
  
  # create memory session
  session_service = InMemorySessionService()
  session = await session_service.create_session(
    app_name=APP_NAME,
    user_id = USER_ID,
    session_id = SESSION_ID
  )
  
  # get the agent
  root_agent, toolset = await get_agent()

  # create runner instance
  runner = Runner(
    app_name=APP_NAME,
    agent=root_agent,
    session_service=session_service
  )
  
  # format query
  content = types.Content(role="user", parts=[types.Part(text=query)])

  responses = runner.run_async(
    user_id = USER_ID,
    session_id = SESSION_ID,
    new_message = content
  )
  
  # print last response
  async for response in responses:
    # print all responses from the runner
    # print("\nRunner response:", response, "\n\n")
    if response.is_final_response:
      last_response = response.content.parts[0].text
  print(f"Agent response: {last_response}")
  

  # close mcp server connection (it should be done automatically when the app is shutdown)
  await toolset.close()

  return last_response

if __name__ == "__main__":
  asyncio.run(main("How is the wheather in Sao Paulo, Brazil now?"))



