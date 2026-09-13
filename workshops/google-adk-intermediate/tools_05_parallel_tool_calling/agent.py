import asyncio
from google.adk.agents import LlmAgent


async def get_weather(city: str) -> dict:
    """Retrieves current weather conditions for a given city."""
    print(f"[Tool Executing] Fetching weather for {city}...")
    await asyncio.sleep(0.5)  # Simulate network latency
    weather_db = {
        "New York": {"temp": "19°C", "condition": "Partly Cloudy"},
        "London": {"temp": "15°C", "condition": "Rainy"},
        "Tokyo": {"temp": "24°C", "condition": "Sunny"},
    }
    return weather_db.get(city, {"temp": "20°C", "condition": "Clear"})


async def get_stock_price(ticker: str) -> dict:
    """Retrieves the latest market share price for a stock ticker."""
    print(f"[Tool Executing] Fetching stock price for {ticker}...")
    await asyncio.sleep(0.5)  # Simulate network latency
    stock_db = {
        "GOOGL": {"price": 182.50, "currency": "USD", "change": "+1.8%"},
        "AAPL": {"price": 224.30, "currency": "USD", "change": "+0.4%"},
        "MSFT": {"price": 445.10, "currency": "USD", "change": "-0.2%"},
    }
    return stock_db.get(ticker.upper(), {"price": 100.0, "currency": "USD", "change": "0.0%"})


async def get_flight_status(flight_number: str) -> dict:
    """Retrieves real-time flight departure and status information."""
    print(f"[Tool Executing] Fetching status for flight {flight_number}...")
    await asyncio.sleep(0.5)  # Simulate network latency
    return {
        "flight": flight_number.upper(),
        "status": "ON_TIME",
        "departure_gate": "B22",
        "estimated_departure": "10:45 AM EST",
    }


# Gemini 2.5 Flash natively invokes multiple tools concurrently in a single turn.
# ADK runs all returned async tool functions in parallel via asyncio.gather.
root_agent = LlmAgent(
    name="executive_briefing_agent",
    model="gemini-2.5-flash",
    description="An executive assistant that gathers weather, stock, and flight data concurrently.",
    instruction=(
        "You are an executive morning assistant. When asked about morning updates, "
        "always use the available tools to look up real-time information and summarize clearly."
    ),
    tools=[get_weather, get_stock_price, get_flight_status],
)
