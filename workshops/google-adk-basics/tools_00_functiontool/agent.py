"""Module: tools_00_functiontool / agent.py

Demonstrates how ADK automatically inspects standard Python functions to generate
Gemini function-calling declarations (JSON schemas).

Concepts Covered:
  - Python Callable as Tool: Passing standard functions directly into `tools=[...]`.
  - Automatic Schema Synthesis: ADK extracts function names, docstrings, and type hints
    to build the underlying `FunctionDeclaration` sent to the model.
  - Required vs. Optional Parameters:
      - Parameters without default values (e.g. `city: str`) become `required`.
      - Parameters with defaults (e.g. `metric: bool = True`) become `optional`.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Querying external APIs (weather, CRM, inventory databases, order tracking, internal microservices).
"""
import os

import requests
from google.adk.agents import LlmAgent


# =====================================================================
# 1. Native Python Function Tool
# =====================================================================
def get_weather(city: str) -> str:
  """Fetches the current weather information for a given city in Celsius.

  Args:
      city: Name of the city to look up (e.g., 'Paris', 'Tokyo', 'San Francisco').

  Returns:
      str: Human-readable weather summary from the wttr.in service.
  """
  if os.getenv("ADK_OFFLINE", "").lower() in {"1", "true", "yes"}:
    return f"{city}: Sunny +21°C"
  endpoint = "https://wttr.in"
  try:
    # Adding m for metric units (Celsius) and format=3 for a concise one-liner output
    response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
    response.raise_for_status()
    return response.text.strip()
  except Exception as err:
    return f"Unable to fetch weather for {city}: {err}"


# =====================================================================
# 2. Agent Definition with Tool Attachment
# =====================================================================
root_agent = LlmAgent(
    name="weather_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="A weather assistant that calls external APIs to retrieve real-time weather.",
    instruction=(
        "You are a friendly weather assistant. When the user asks about the weather in any location, "
        "always use the `get_weather` tool to retrieve current real-time data before answering."
    ),
    tools=[get_weather],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - tool_choice / mode: Gemini supports AUTO (model decides), ANY (model must call a tool), or NONE (tools disabled).
    # - tool_context: Functions can accept `tool_context: ToolContext` as an argument to read/write session state.
    # - generate_content_config: Adjust temperature (e.g., 0.2 for tool calling precision).
)