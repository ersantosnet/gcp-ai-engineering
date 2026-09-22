# 🔌 Lesson 11: Local MCP Integration (FastMCP & Stdio Transport)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 11: Local MCP Integration (FastMCP & Stdio Transport)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 11: Local MCP Integration (FastMCP & Stdio Transport)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 11: Local MCP Integration (FastMCP & Stdio Transport)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

The **Model Context Protocol (MCP)** is the open standard for connecting AI agents to tools, data sources, and services. In this lesson, you will connect your ADK agent to a local FastMCP server running over standard input/output (**Stdio**).

---

## 🌟 Concept & Motivation

Instead of hardcoding APIs directly into the agent codebase, MCP decouples the tool implementation into an independent server process:
- **`server.py`**: A lightweight FastMCP service exposing weather lookup tools.
- **`McpToolset` + `StdioConnectionParams`**: ADK spawns the MCP server as a subprocess, negotiates JSON-RPC 2.0 handshakes over Stdio pipes, and registers the server's tools with Gemini automatically.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Agent as root_agent (ADK)
    participant Toolset as McpToolset (Stdio)
    participant Subprocess as FastMCP Server (server.py)
    participant External as Weather API (wttr.in)

    Note over Agent, Toolset: Agent initializes StdioConnectionParams
    Toolset->>Subprocess: Spawns 'python server.py' via Stdio pipes
    Subprocess-->>Toolset: JSON-RPC 2.0 Tool Manifest (get_current_weather)
    Toolset-->>Agent: Registers get_current_weather with Gemini
    
    Agent->>Toolset: Execute Tool: get_current_weather(city="Sao Paulo")
    Toolset->>Subprocess: JSON-RPC: tools/call
    Subprocess->>External: GET https://wttr.in/Sao Paulo
    External-->>Subprocess: Weather forecast string
    Subprocess-->>Toolset: JSON-RPC Result
    Toolset-->>Agent: Returns formatted weather text
```

---

## 🔍 Code Walkthrough

### 1. The FastMCP Server (`server.py`)
```python
from mcp.server.fastmcp import FastMCP
import requests

mcp = FastMCP("Weather Service")

@mcp.tool()
def get_current_weather(city: str) -> str:
    """Get current weather in a city."""
    endpoint = "https://wttr.in"
    response = requests.get(f"{endpoint}/{city}")
    return response.text

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

### 2. Connecting ADK to Stdio (`agent.py`)
```python
import os, sys
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams

server_script = os.path.join(os.path.dirname(__file__), "server.py")

toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params={"command": sys.executable, "args": [server_script]}
    )
)

root_agent = LlmAgent(
    name="mcp_stdio_weather_agent",
    model="gemini-2.5-flash",
    description="An agent that uses a local MCP weather service via Stdio.",
    instruction="You are a weather assistant. Use the MCP weather tool to look up weather information.",
    tools=[toolset],
)
```

### 3. Cleanup in Standalone Runner (`agent_noweb.py`)
```python
try:
    responses = runner.run_async(...)
    async for response in responses:
        ...
finally:
    # Always close toolset to terminate subprocess cleanly
    await toolset.close()
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Stdio transport is ideal for local CLI tools, filesystem access, and local developer workstations.
- Always call `await toolset.close()` in scripts to gracefully terminate child subprocesses.
- Tools are discovered dynamically at startup; any changes to `server.py` are immediately reflected when the agent boots.

---

## 📚 Official Documentation Links
- [Google ADK MCP Guide](https://adk.dev/mcp/)
- [Model Context Protocol Specification](https://modelcontextprotocol.io/)
- [FastMCP Python SDK](https://github.com/jlowin/fastmcp)
