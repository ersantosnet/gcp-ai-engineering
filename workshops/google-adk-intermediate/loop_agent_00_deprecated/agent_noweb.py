from google.adk.agents import LlmAgent, SequentialAgent, LoopAgent
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.genai import types
import asyncio
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

APP_NAME = "loop_agent_00_noweb"
USER_ID = "user_001"
SESSION_ID = "session_001"



# define capital agent
basic_agent = LlmAgent(
    name = "BasicArchagent",
    model="gemini-2.5-flash",
    instruction= "You are an agent specialized in the software architecture." \
    "You need to propose basic system design for the given scenario",
    output_key= "basic_arch_output"
)

# define critique agent
critique_design_agent = LlmAgent(
    name = "critique_agent",
    model="gemini-2.5-flash",
    instruction= """ You are an agent specialized in critiquing software architecture designs.
You need to critique the provided design and suggest improvements for scalability, maintainability, and performance.

**Input**:
{basic_arch_output}

""",
    output_key= "critique_output"
)

# define refine agent
refine_design_agent = LlmAgent(
    name = "refine_agent",
    model="gemini-2.5-flash", 
    instruction= """ You are an agent specialized in refining the given architecture design.
IF the design is good, you should return the design as is with the phrase "The design is good"
Else, you need to refine the provided design based on the critique and suggest improvements for scalability, maintainability, and performance.

**Input**:
{basic_arch_output}
{critique_output}

""",
)

# define sequential agent that uses capital and population agents
loop_agent = LoopAgent(
    name = "loop_agent",
    sub_agents=[critique_design_agent, refine_design_agent],
    max_iterations = 3 #Maximum number of iterations to run the loop agent. It will stop if the design is good.
)



# Step 1: get the agent
async def get_agent():
  """get the root agent."""
  # this function will be called once when the app is initialized
  # ADK will call this function to get the root agent

  # define sequential agent that uses capital and population agents
  root_agent = SequentialAgent(
      name = "sequential_agent",
      sub_agents=[basic_agent, loop_agent],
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
  asyncio.run(main('give me a system design for URL shortening service'))




