"""Module: tools_01_agenttool / agent.py

Demonstrates hierarchical multi-agent composition using `AgentTool(agent=...)`.
Wraps a specialized downstream agent as a callable function tool inside an orchestrator agent.

Concepts Covered:
  - `AgentTool`: Exposes an agent as a callable tool, invoking it synchronously from the caller's perspective.
  - Sub-Agent vs AgentTool:
      - `sub_agents`: Transfers control or delegates turns (routing/handoff).
      - `AgentTool`: Subordinate agent acts like an external API; caller retains control after receiving the result.
  - Context Isolation: Sub-agent can have its own distinct tools, instructions, and prompt optimization.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Master coordinator agents delegating domain-specific tasks to dedicated specialists
  (e.g., Code Review Agent, SQL Query Generator, Summarizer, Compliance Validator).
"""
import os

import requests
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool


# =====================================================================
# 1. Specialist Function Tool
# =====================================================================
def get_weather(city: str) -> str:
  """Fetches raw weather conditions for a given city in Celsius.

  Args:
      city: Name of the target city (e.g., 'Tokyo', 'London').

  Returns:
      str: Raw weather description.
  """
  if os.getenv("ADK_OFFLINE", "").lower() in {"1", "true", "yes"}:
    return f"{city}: Clear +20°C"
  endpoint = "https://wttr.in"
  try:
    response = requests.get(f"{endpoint}/{city}?m&format=3", timeout=10)
    response.raise_for_status()
    return response.text.strip()
  except Exception as err:
    return f"Weather unavailable for {city}: {err}"


# =====================================================================
# 2. Specialist Sub-Agent
# =====================================================================
# This agent has its own specific prompt and its own set of tools (get_weather).
summary_agent = LlmAgent(
    name="weather_summary_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Specialist agent that retrieves weather and summarizes key temperature statistics.",
    instruction=(
        "You are a meteorology specialist. When asked about weather in a city, "
        "use the `get_weather` tool and summarize the forecast strictly focusing "
        "on expected conditions and temperature."
    ),
    tools=[get_weather],
    # 💡 Learning Note: Other Useful Options
    # - model: You could choose a smaller, faster model (e.g. 'gemini-3.5-flash-lite')
    #   for narrow specialist tasks to minimize cost and latency.
)


# =====================================================================
# 3. Root Orchestrator Agent
# =====================================================================
# AgentTool converts summary_agent into a tool function declaration.
# When the root agent decides to call it, ADK runs the summary_agent sub-pipeline,
# collects its final response, and feeds it back to the root agent as tool output.
root_agent = LlmAgent(
    name="root_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Main coordinator assistant that delegates weather inquiries to the summary agent.",
    instruction=(
        "You are a general helpful assistant. When the user asks about weather, "
        "delegate the query to `weather_summary_agent` via the AgentTool."
    ),
    tools=[AgentTool(agent=summary_agent)],
    # 💡 Learning Note:
    # - AgentTool can take `name` or `description` overrides if you want the tool
    #   name in the LLM declaration to differ from agent.name.
)