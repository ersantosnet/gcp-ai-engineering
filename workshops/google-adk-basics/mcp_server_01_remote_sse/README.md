# 📡 Lesson 12: Remote MCP Tools (Server-Sent Events / SSE)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 12: Remote MCP Tools (Server-Sent Events / SSE)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 12: Remote MCP Tools (Server-Sent Events / SSE)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 12: Remote MCP Tools (Server-Sent Events / SSE)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In Lesson 11, you ran an MCP server locally via Stdio. In this lesson, you will connect your ADK agent to a **remote MCP service** over HTTP using **Server-Sent Events (SSE)**.

---

## 🌟 Concept & Motivation

In distributed microservice environments, agents and tools often live on separate machines:
- **`server.py`**: A standalone HTTP service listening on port 8000 using SSE (`http://localhost:8000/sse`).
- **`SseConnectionParams`**: Connects ADK across the network to the running SSE endpoint. The server streams tool updates and responses over an persistent HTTP event stream.

*(Note: While SSE is widely supported, the MCP community is actively transitioning towards Streamable HTTP for lower overhead, as covered in Lesson 13).*

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Agent as root_agent (ADK)
    participant Client as McpToolset (SseConnectionParams)
    participant Server as Remote MCP Server (server.py on :8000)

    Note over Server: Server starts and binds to http://localhost:8000/sse
    Client->>Server: HTTP GET /sse (Establishes persistent SSE channel)
    Server-->>Client: HTTP 200 SSE Stream + Endpoint URI
    Client->>Server: HTTP POST /messages (Handshake & tool discovery)
    Server-->>Client: Returns list of available tools (get_current_weather)
    
    Agent->>Client: Execute get_current_weather(city="Tokyo")
    Client->>Server: HTTP POST /messages (Call tool)
    Server-->>Client: Streams tool response over SSE stream
    Client-->>Agent: Returns weather data to Gemini
```

---

## 🔍 Code Walkthrough

### 1. The SSE Server (`server.py`)
```python
from mcp.server.fastmcp import FastMCP
import requests

mcp = FastMCP("Weather Service")

@mcp.tool()
def get_current_weather(city: str) -> str:
    """Get current weather in a city."""
    endpoint = "https://wttr.in"
    return requests.get(f"{endpoint}/{city}").text

if __name__ == "__main__":
    mcp.run(transport="sse")  # Listens on http://localhost:8000/sse
```

### 2. Connecting ADK via SSE (`agent.py`)
```python
import os
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, SseConnectionParams

sse_url = os.getenv("MCP_SSE_URL", "http://localhost:8000/sse")

toolset = McpToolset(
    connection_params=SseConnectionParams(url=sse_url)
)

root_agent = LlmAgent(
    name="mcp_sse_weather_agent",
    model="gemini-2.5-flash",
    description="An agent that accesses remote MCP weather tools over Server-Sent Events (SSE).",
    instruction="You are a weather assistant. Use the remote MCP weather tool to look up weather data.",
    tools=[toolset],
)
```

---

## 🚀 How to Run

### Step 1: Start the Remote MCP Server
In your first terminal:
```bash
uv run python server.py
```

### Step 2: Run the Agent
In your second terminal:
```bash
# Option A: Interactive Web UI
adk web

# Option B: Standalone Terminal Runner
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- SSE allows decoupling tool services into independently scalable containers.
- Environment variables (`MCP_SSE_URL`) allow switching between staging and production tool endpoints without code changes.
- Ensure proper health checks and keep-alive pings in production networks.

---

## 📚 Official Documentation Links
- [Google ADK MCP Guide](https://adk.dev/mcp/)
- [Model Context Protocol SSE Transport](https://modelcontextprotocol.io/docs/concepts/transports#server-sent-events-sse)
