from google.adk.agents import LlmAgent # or import Agent 
from pydantic import BaseModel, Field

# Used for input
class Country(BaseModel):
  country : str = Field(..., description="The name of the country in which you need to provide the capital. For example: France, Brazil, etc.") # This description tell the agent how to use the variable

# Used for output
class Capital(BaseModel):
  capital : str = Field(..., description="Capital of the country") # This description tell the agent how to use the variable

# initialize the agent 
root_agent = LlmAgent(
  name = "simple_agent",
  model = "gemini-2.5-flash",
  description="a simple agent that responds to user requests",
  instruction = "You are a helpful assistant for providing country capitals. Your only job is to provide the capital of the country passed as input in a JSON formar like {'country': 'country_name'}. You always use the output schema to return the capital. Don't add any additional text, just return the capital." ,
  input_schema = Country,
  output_schema = Capital,
  output_key = "found_capital", # to be used later when the agent needs to pass data to another agent. In adk web you see that in the "State" tab
) 