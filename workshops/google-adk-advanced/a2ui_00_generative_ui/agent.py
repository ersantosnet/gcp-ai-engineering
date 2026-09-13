"""Lesson: A2UI (Agent-to-User Interface) Generative UI Widgets.

Demonstrates emitting declarative UI widget blueprints (`UiWidget`) via
`tool_context.actions.render_ui_widgets`. Instead of generating raw, unsafe HTML,
the agent emits structured component models that frontends (ADK Web, Flutter GenUI,
or React) map to native design-system components.
"""

from google.adk.agents import LlmAgent
from google.adk.events.ui_widget import UiWidget
from google.adk.tools import ToolContext


def get_flight_status(flight_number: str, tool_context: ToolContext) -> dict:
  """Retrieves real-time flight details and emits a declarative A2UI card widget.

  Args:
      flight_number: The airline flight code (e.g. 'UA-482', 'AA-104').
      tool_context: Injected execution context with event actions.

  Returns:
      dict: Flight summary data for model reasoning.
  """
  flight_data = {
      "flight_number": flight_number.upper(),
      "carrier": "United Airlines" if "UA" in flight_number.upper() else "American Airlines",
      "origin": "SFO (San Francisco)",
      "destination": "JFK (New York)",
      "departure_time": "14:30 PST",
      "arrival_time": "22:50 EST",
      "gate": "B24",
      "status": "ON_TIME",
  }

  # Build the declarative A2UI widget blueprint
  card_widget = UiWidget(
      id=f"widget-flight-{flight_number.lower()}",
      provider="a2ui",
      payload={
          "component": "FlightStatusCard",
          "title": f"Flight {flight_data['flight_number']} Details",
          "status": flight_data["status"],
          "fields": [
              {"label": "Carrier", "value": flight_data["carrier"]},
              {"label": "Route", "value": f"{flight_data['origin']} -> {flight_data['destination']}"},
              {"label": "Departure", "value": flight_data["departure_time"]},
              {"label": "Arrival", "value": flight_data["arrival_time"]},
              {"label": "Gate", "value": flight_data["gate"]},
          ],
          "actions": [
              {"label": "Track Flight", "type": "open_url", "url": f"https://example.com/flights/{flight_number}"},
              {"label": "Share Boarding Pass", "type": "share", "target": "sms"},
          ],
      },
  )

  # Attach widget to EventActions for client-side rendering
  if tool_context.actions.render_ui_widgets is None:
    tool_context.actions.render_ui_widgets = []
  tool_context.actions.render_ui_widgets.append(card_widget)

  return flight_data


root_agent = LlmAgent(
    name="A2uiTravelAssistant",
    model="gemini-2.5-flash",
    description="Travel assistant capable of emitting rich interactive Generative UI cards for flight tracking.",
    instruction=(
        "You are a helpful travel assistant. When users ask for flight information, use the "
        "get_flight_status tool. Present a warm, clear conversational summary while the tool "
        "automatically delivers the interactive flight card to the user interface."
    ),
    tools=[get_flight_status],
)
