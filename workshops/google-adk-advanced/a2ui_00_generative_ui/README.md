# 🎨 Lesson: A2UI (Agent-to-User Interface) Generative UI


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🎨 Lesson: A2UI (Agent-to-User Interface) Generative UI** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🎨 Lesson: A2UI (Agent-to-User Interface) Generative UI**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🎨 Lesson: A2UI (Agent-to-User Interface) Generative UI**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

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

> [!NOTE]
> **`a2ui-agent-sdk` (Pre-1.0) Integration:** In addition to emitting `UiWidget` payloads directly via `tool_context.actions.render_ui_widgets`, you can attach `send_a2ui_to_client_toolset` from `a2ui-agent-sdk` (`0.9.*`, pre-1.0) to stream declarative A2UI v0.9 component trees to Flutter GenUI and React A2UI clients.
