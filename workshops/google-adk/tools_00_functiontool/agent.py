from google.adk.agents import LlmAgent # or import Agent 
import requests

"""
Learning note: Any input arguments for tools will be extracted from the user's prompt. 
   If the input argument does not have a default value it will be considered a required argument. 
   If it has a default value it will be considered an optional argument.
"""
def get_weather(city: str) -> str:
    """Fetches the weather information for a given city in Celsius.

    Args:
        city (str): Name of the city to get weather for

    Returns:
        str: Weather information with temperature in Celsius
    """
    endpoint = "https://wttr.in"
    # Adding m for metric units (Celsius)
    response = requests.get(f"{endpoint}/{city}?m")
    return response.text


# initialize the agent
root_agent = LlmAgent(
  name = "simple_agent",
  model = "gemini-2.5-flash",
  description="a simple agent that responds to user requests",
  instruction = "You are a helpful assistant.",
  tools = [get_weather]
)