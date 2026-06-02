from google.adk.agents import LlmAgent # or import Agent 
from google.adk.tools import AgentTool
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


# initialize the agent to be used as a tool
summary_agent = LlmAgent(
  name = "weather_summary_agent",
  model = "gemini-2.5-flash",
  description="This agent summarizes the weather forecast.",
  instruction = "You are a helpful assistant that summarizes the weather forecast in just min and max temperatures.",
  tools = [get_weather]
)


# initialize the root agent
root_agent = LlmAgent(
  name = "root_agent",
  model = "gemini-2.5-flash",
  description="This agent get the weather forecast for a given city and summarizes it.",
  instruction = "You are a helpful weather assistant. Use the weather_summary_agent to get the weather forecast for a given city.",
  tools = [AgentTool(agent=summary_agent)]
)