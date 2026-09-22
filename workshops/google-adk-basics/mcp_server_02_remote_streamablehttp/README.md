# 🚀 Lesson 13: Modern Remote Tools (Streamable HTTP Transport)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 13: Modern Remote Tools (Streamable HTTP Transport)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 13: Modern Remote Tools (Streamable HTTP Transport)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 13: Modern Remote Tools (Streamable HTTP Transport)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In Lesson 12, you used Server-Sent Events (SSE). In this lesson, you will use the modern, recommended standard for remote Model Context Protocol integration: **Streamable HTTP**.

---

## 🌟 Concept & Motivation

While SSE requires persistent streaming connections that can struggle through corporate firewalls, reverse proxies, and Cloud Run serverless scale-to-zero architectures:
- **`StreamableHTTPConnectionParams`**: Uses standard HTTP POST requests with streaming chunked transfer encoding (`http://localhost:8000/mcp`).
- **Higher Throughput & Reliability**: Bypasses browser connection limits, plays gracefully with load balancers, and minimizes socket exhaustion.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart LR
    subgraph AGENT_HOST["ADK Agent Host"]
        AGENT["root_agent (LlmAgent)"]
        TOOLSET["McpToolset (StreamableHTTP)"]
    end

    subgraph NETWORK["HTTP / Load Balancer"]
        POST["HTTP POST /mcp (Chunked JSON-RPC)"]
    end

    subgraph REMOTE_MCP["Remote FastMCP Service (:8000)"]
        SERVER["FastMCP Server (transport='streamable-http')"]
        TOOL["get_current_weather"]
    end

    AGENT --> TOOLSET
    TOOLSET -->|"Streamable HTTP POST"| POST
    POST --> SERVER
    SERVER --> TOOL
    TOOL -->|"Chunked JSON-RPC Stream"| TOOLSET
    TOOLSET -->|"Grounded Output"| AGENT
```

---

## 🔍 Code Walkthrough

### 1. The Streamable HTTP Server (`server.py`)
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
    # Modern recommended standard transport
    mcp.run(transport="streamable-http")
```

### 2. Connecting ADK via Streamable HTTP (`agent.py`)
```python
import os
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

mcp_url = os.getenv("MCP_HTTP_URL", "http://localhost:8000/mcp")

toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(url=mcp_url)
)

root_agent = LlmAgent(
    name="mcp_streamable_http_weather_agent",
    model="gemini-2.5-flash",
    description="An agent that accesses remote MCP weather tools over modern Streamable HTTP.",
    instruction="You are a weather assistant. Use the remote Streamable HTTP weather tool to look up weather data.",
    tools=[toolset],
)
```

---

## 🚀 How to Run

### Step 1: Start the Streamable HTTP Server
```bash
uv run python server.py
```

### Step 2: Run the Agent
```bash
# Option A: Interactive Web UI
adk web

# Option B: Standalone Terminal Runner
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- **Prefer Streamable HTTP**: It is the modern industry standard for remote MCP services, especially when deploying on Google Cloud Run or Kubernetes.
- It operates over standard HTTP ports without requiring long-lived socket pinning.

---

## 📚 Official Documentation Links
- [Google ADK MCP Streamable HTTP](https://adk.dev/mcp/)
- [Model Context Protocol Specification](https://modelcontextprotocol.io/)
