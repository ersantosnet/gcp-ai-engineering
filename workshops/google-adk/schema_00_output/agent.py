from google.adk.agents import LlmAgent # or import Agent 
from pydantic import BaseModel, Field

class Capital(BaseModel):
  capital : str = Field(..., description="Capital of the country") # This description tell the agent how to use the variable

# initialize the agent
root_agent = LlmAgent(
  name = "simple_agent",
  model = "gemini-2.5-flash",
  description="a simple agent that responds to user requests",
  instruction = "You are a helpful assistant for providing country capitals. You always use the output schema to return the capital. Don't add any additional text, just return the capital." ,
  output_schema = Capital,
  output_key = "found_capital", # to be used later when the agent needs to pass data to another agent. In adk web you see that in the "State" tab
)