# 🎨 Lesson: A2UI (Agent-to-User Interface) Generative UI

In traditional conversational systems, agents respond with flat markdown text. While adequate for basic answers, modern user interfaces require **rich, interactive generative UI**: dynamic cards, real-time status trackers, data tables, and actionable buttons.

Generating raw HTML or executable JavaScript directly from an LLM introduces severe security vulnerabilities (XSS, DOM clobbering, code injection). The **Agent-to-User Interface (A2UI)** protocol solves this by having agents emit **declarative component blueprints** that client applications map safely to pre-approved native design-system components.

In this lesson, you will learn how to emit A2UI widgets in Google ADK using **`UiWidget`** and **`tool_context.actions.render_ui_widgets`**.

---

## 🌟 Architecture & Protocol Flow

The tool constructs a declarative `UiWidget` schema and appends it to `tool_context.actions.render_ui_widgets`. The ADK runtime transmits the widget payload in the turn events directly to the frontend (such as ADK Web, Flutter GenUI, React, or Angular):

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Frontend as Client App / ADK Web UI
    participant Agent as A2uiTravelAssistant
    participant Tool as get_flight_status()
    participant Actions as EventActions.render_ui_widgets

    User->>Frontend: "What is the status of flight UA-482?"
    Frontend->>Agent: Process message
    Agent->>Tool: Execute get_flight_status("UA-482")
    Note over Tool: Prepares FlightStatusCard JSON blueprint
    Tool->>Actions: Append UiWidget(provider="a2ui", payload={...})
    Tool-->>Agent: Return summary data for LLM reasoning
    Agent-->>Frontend: Stream text + emit UI render event
    Note over Frontend: Client component catalog maps<br/>"FlightStatusCard" to native UI widget
    Frontend-->>User: Render Interactive Flight Card & Action Buttons!
```

---

## 🔑 Key Concepts

### 1. Declarative Blueprints vs Executable Code
Instead of writing HTML or React JSX inside prompt strings, the agent emits structured JSON:
```python
from google.adk.events.ui_widget import UiWidget

card_widget = UiWidget(
    id="widget-flight-ua482",
    provider="a2ui",
    payload={
        "component": "FlightStatusCard",
        "title": "Flight UA-482 Details",
        "status": "ON_TIME",
        "fields": [
            {"label": "Carrier", "value": "United Airlines"},
            {"label": "Route", "value": "SFO -> JFK"},
        ],
        "actions": [
            {"label": "Track Flight", "type": "open_url", "url": "..."},
        ],
    },
)
```

### 2. Attaching to EventActions
Tools access `ToolContext` and attach widgets to `render_ui_widgets`:
```python
def get_flight_status(flight_number: str, tool_context: ToolContext) -> dict:
    # ... build card_widget ...
    if tool_context.actions.render_ui_widgets is None:
        tool_context.actions.render_ui_widgets = []
    tool_context.actions.render_ui_widgets.append(card_widget)
    return flight_data
```

### 3. Native ADK Web & Client Integration
When running in `adk web`, ADK's web interface detects `render_ui_widgets` and renders interactive component cards directly in the browser chat bubbles.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative agent definition with `get_flight_status` generating `UiWidget` components.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner showing direct widget construction and event stream inspection offline.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-advanced` folder:
```bash
adk web
```
Select **`a2ui_00_generative_ui`** and ask:
```text
Can you check flight UA-482 for me?
```
Observe the rich flight details card rendered in the chat window.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly:
```bash
cd a2ui_00_generative_ui
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Generative UI (A2UI)](https://adk.dev/integrations/a2ui/)
* [Gemini Enterprise Agent Platform Build Architecture](https://docs.cloud.google.com/gemini/enterprise/docs/)
* [EventActions and UI Widgets](https://adk.dev/events/)
