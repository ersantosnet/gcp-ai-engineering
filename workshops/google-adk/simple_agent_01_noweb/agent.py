from google.adk.agents import LlmAgent # or import Agent 
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.genai import types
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

  # create the agent
  root_agent = LlmAgent(
    name = "simple_agent",
    model = "gemini-2.5-flash",
    description="a simple agent that responds to user requests",
    instruction = "You are a helpful assistant.",
  )
  return root_agent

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
  root_agent = await get_agent()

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
    if response.is_final_response:
      last_response = response.content.parts[0].text
      print(f"Agent response: {last_response}")
  
  return last_response

if __name__ == "__main__":
  asyncio.run(main("Hello, how are you?"))
  asyncio.run(main("What is the capital of France?"))
  asyncio.run(main("What is the square root of 144?"))
  asyncio.run(main("What is the chemical formula for water?"))


