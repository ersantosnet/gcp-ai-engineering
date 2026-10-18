# ⚡ Lesson 13: Parallel Tool Calling & Latency Optimization


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **⚡ Lesson 13: Parallel Tool Calling & Latency Optimization** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **⚡ Lesson 13: Parallel Tool Calling & Latency Optimization**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **⚡ Lesson 13: Parallel Tool Calling & Latency Optimization**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

When a user asks a compound question requiring multiple data sources, executing tools sequentially introduces severe latency bottlenecks. In this lesson, you will master **Parallel Tool Calling** to execute multiple tools concurrently in a single turn.

---

## 🌟 Concept & Motivation

As highlighted in your Theme guide (*"10. Google's ADK : How to improve Latency by making Tool calls in Parallel ?"*):
- In traditional LLM frameworks, if an agent needs three separate API calls (weather, stocks, flights), it executes them one by one across 3 separate LLM inference round-trips.
- **Gemini 2.5 Flash + ADK**: When presented with compound user intents, Gemini generates multiple `FunctionCall` objects in a single turn.
- The ADK runtime immediately launches all corresponding `async def` tool functions concurrently via Python's `asyncio` event loop.
- Instead of paying `T1 + T2 + T3` latency, the total tool execution time is `max(T1, T2, T3)`, drastically cutting user wait times!

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Agent as root_agent (LlmAgent)
    participant Gemini as Gemini 2.5 Flash
    participant W as get_weather
    participant S as get_stock_price
    participant F as get_flight_status

    User->>Agent: "Morning update: Weather in NY, GOOGL price, Flight AA100"
    Agent->>Gemini: Compound query
    Gemini-->>Agent: Emits 3 parallel FunctionCalls in single turn!
    
    par Concurrent Tool Execution
        Agent->>W: get_weather("New York")
    and
        Agent->>S: get_stock_price("GOOGL")
    and
        Agent->>F: get_flight_status("AA100")
    end
    
    W-->>Agent: Weather result
    S-->>Agent: Stock result
    F-->>Agent: Flight result
    
    Agent->>Gemini: Sends all 3 function responses simultaneously
    Gemini-->>Agent: Synthesizes unified morning briefing
    Agent-->>User: Final Response
```

---

## 🔍 Code Walkthrough

### 1. Defining Independent Async Tools (`agent.py`)
```python
import asyncio
from google.adk.agents import LlmAgent

async def get_weather(city: str) -> dict:
    """Retrieves current weather conditions for a given city."""
    await asyncio.sleep(0.5)
    return {"temp": "19°C", "condition": "Partly Cloudy"}

async def get_stock_price(ticker: str) -> dict:
    """Retrieves the latest market share price for a stock ticker."""
    await asyncio.sleep(0.5)
    return {"price": 182.50, "currency": "USD"}

async def get_flight_status(flight_number: str) -> dict:
    """Retrieves real-time flight departure and status information."""
    await asyncio.sleep(0.5)
    return {"status": "ON_TIME", "gate": "B22"}

root_agent = LlmAgent(
    name="executive_briefing_agent",
    model="gemini-3.8-flash",
    description="An executive assistant that gathers weather, stock, and flight data concurrently.",
    instruction="When asked for morning briefings, use all relevant tools to provide an executive summary.",
    tools=[get_weather, get_stock_price, get_flight_status],
)
```

### 2. Benchmarking Wall-Clock Latency (`agent_noweb.py`)
```python
query = "Good morning! Can you give me the weather in New York, the stock price of GOOGL, and the status of flight AA100?"
# All 3 tools run concurrently, taking ~0.5s instead of ~1.5s!
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
The Web UI will show all 3 tool calls firing simultaneously.

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

Expected Output:
```text
[Tool Executing] Fetching weather for New York...
[Tool Executing] Fetching stock price for GOOGL...
[Tool Executing] Fetching status for flight AA100...

⏱️ Total Wall-Clock Time: ~1.2s (All 3 tools executed concurrently!)
```

---

## 💡 Key Takeaways & Best Practices
- Always write tool functions as `async def` when performing I/O, database queries, or external HTTP requests.
- Independent tools are dispatched concurrently by ADK's event loop automatically.
- Designing granular, single-responsibility tools allows the model to compose parallel calls dynamically.

---

## 📚 Official Documentation Links
- [Google ADK Tool Calling](https://adk.dev/tools-custom/)
- [Gemini Parallel Function Calling Guide](https://ai.google.dev/gemini-api/docs/function-calling#parallel-function-calling)
