from google.adk.agents import LlmAgent # or import Agent 



# initialize the agent
root_agent = LlmAgent(
  name = "simple_agent",
  model = "gemini-2.5-flash",
  description="a simple agent that responds to user requests",
  instruction = "You are a helpful assistant.",
)