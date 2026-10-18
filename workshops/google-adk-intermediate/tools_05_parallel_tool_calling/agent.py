"""Module: tools_05_parallel_tool_calling / agent.py

Demonstrates single-turn parallel tool calling using Gemini 2.5 and ADK's
underlying `asyncio.gather` tool dispatcher.

Concepts Covered:
  - Parallel Tool Calling: The model returns multiple `FunctionCall` objects in a single turn.
  - Asynchronous Tool Execution (`async def`): When functions are defined with `async def`,
    ADK executes all requested tool calls concurrently via `asyncio.gather`.
  - Latency Optimization: Replaces serial tool waiting (`t1 + t2 + t3`) with concurrent execution
    (`max(t1, t2, t3)`), cutting response latency dramatically for compound queries.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Executive morning briefings, flight/hotel/car rental travel search, unified health check monitors,
  and cross-system dashboard aggregation.
"""
import os

import asyncio
from google.adk.agents import LlmAgent


# =====================================================================
# 1. Async Tool Functions (Simulating Independent Microservices)
# =====================================================================
async def get_weather(city: str) -> dict:
  """Retrieves current weather conditions for a given city.

  Args:
      city: Target city name (e.g., 'New York', 'London', 'Tokyo').

  Returns:
      dict: Weather temperature and summary.
  """
  print(f"\n⚡ [Parallel Tool] Fetching weather for '{city}'...")
  await asyncio.sleep(0.5)  # Simulate 500ms network latency
  weather_db = {
      "New York": {"temp": "19°C", "condition": "Partly Cloudy"},
      "London": {"temp": "15°C", "condition": "Rainy"},
      "Tokyo": {"temp": "24°C", "condition": "Sunny"},
  }
  return weather_db.get(city, {"temp": "20°C", "condition": "Clear"})


async def get_stock_price(ticker: str) -> dict:
  """Retrieves the latest market share price for a stock ticker.

  Args:
      ticker: Stock symbol (e.g., 'GOOGL', 'AAPL', 'MSFT').

  Returns:
      dict: Pricing and percentage change data.
  """
  print(f"\n⚡ [Parallel Tool] Fetching stock price for '{ticker}'...")
  await asyncio.sleep(0.5)  # Simulate 500ms network latency
  stock_db = {
      "GOOGL": {"price": 182.50, "currency": "USD", "change": "+1.8%"},
      "AAPL": {"price": 224.30, "currency": "USD", "change": "+0.4%"},
      "MSFT": {"price": 445.10, "currency": "USD", "change": "-0.2%"},
  }
  return stock_db.get(ticker.upper(), {"price": 100.0, "currency": "USD", "change": "0.0%"})


async def get_flight_status(flight_number: str) -> dict:
  """Retrieves real-time flight departure and gate status information.

  Args:
      flight_number: Flight identifier (e.g., 'AA100', 'UA240').

  Returns:
      dict: Gate and departure schedule information.
  """
  print(f"\n⚡ [Parallel Tool] Fetching status for flight '{flight_number}'...")
  await asyncio.sleep(0.5)  # Simulate 500ms network latency
  return {
      "flight": flight_number.upper(),
      "status": "ON_TIME",
      "departure_gate": "B22",
      "estimated_departure": "10:45 AM EST",
  }


# =====================================================================
# 2. Executive Briefing Agent Definition
# =====================================================================
# When the user asks a compound question covering multiple domains,
# Gemini 2.5 Flash produces parallel function calls in one step.
root_agent = LlmAgent(
    name="executive_briefing_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An executive assistant that gathers weather, stock, and flight data concurrently.",
    instruction=(
        "You are an executive morning assistant. When asked about morning updates or multiple topics, "
        "always use the available tools concurrently to look up real-time information and summarize clearly."
    ),
    tools=[get_weather, get_stock_price, get_flight_status],
    # 💡 Learning Note: Other Useful Options
    # - Synchronous vs Asynchronous tools: If tools are def instead of async def,
    #   ADK executes them sequentially. Always use `async def` for tools that can run in parallel.
)
