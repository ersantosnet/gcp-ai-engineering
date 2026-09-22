# 🔌 Lesson: Model Context Protocol (MCP) Client (`McpToolset`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson: Model Context Protocol (MCP) Client (`McpToolset`)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson: Model Context Protocol (MCP) Client (`McpToolset`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson: Model Context Protocol (MCP) Client (`McpToolset`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

The **Model Context Protocol (MCP)** is an open standard created to connect AI applications to external tools, databases, and contextual data sources securely and reliably across process and language boundaries.

In this lesson, you will learn how to integrate an external MCP server into Google ADK using **`McpToolset`** and **`StdioConnectionParams`**.

---

## 🌟 Architecture & Protocol Flow

The `McpToolset` runs as an in-process proxy within the ADK agent runtime. It spawns the target MCP server as a subprocess (or connects over HTTP/SSE), conducts the initial capability handshake, fetches all advertised tools via `list_tools`, and translates them dynamically into native ADK tools for Gemini:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as ADK Runner / Web UI
    participant Agent as FinancialAdvisoryAgent
    participant Toolset as McpToolset (In-Process Proxy)
    participant Subprocess as External MCP Server (server_mcp.py)

    Note over Toolset,Subprocess: Handshake: Initialized over standard I/O (JSON-RPC)
    Toolset->>Subprocess: list_tools()
    Subprocess-->>Toolset: Tools: [calculate_compound_interest, estimate_monthly_loan_payment]
    
    User->>Runner: "Calculate $15,000 invested at 6.5% for 4 years"
    Runner->>Agent: Process prompt
    Agent->>Toolset: Execute calculate_compound_interest(principal=15000, rate_percent=6.5, years=4)
    Toolset->>Subprocess: JSON-RPC call_tool("calculate_compound_interest", args)
    Subprocess-->>Toolset: Return {total_amount_usd: 19296.99, interest_earned_usd: 4296.99}
    Toolset-->>Agent: Formatted Tool Result
    Agent-->>Runner: Synthesize advisory response
    Runner-->>User: Display final investment report
```

---

## 🔑 Key Concepts

### 1. `McpToolset` with `StdioConnectionParams`
ADK supports connecting to MCP servers via standard input/output (stdio), Server-Sent Events (SSE), or HTTP streams:
```python
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset, StdioConnectionParams
from mcp.client.stdio import StdioServerParameters

mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[server_script_path],
        )
    )
)
```

### 2. Attaching to `LlmAgent`
Like any native ADK toolset, simply pass `mcp_toolset` in the `tools` array:
```python
root_agent = LlmAgent(
    name="FinancialAdvisoryAgent",
    model="gemini-2.5-flash",
    instruction="Use the external MCP calculation tools to evaluate investments.",
    tools=[mcp_toolset],
)
```

### 3. Dynamic Tool Translation
When Gemini queries available tools, `McpToolset` automatically maps the MCP JSON schemas into Gemini function declarations. When Gemini emits a function call, `McpToolset` serializes it into a JSON-RPC request sent to the server.

---

## 📂 Code Structure

* [`server_mcp.py`](./server_mcp.py): Standalone MCP server exposing calculation tools over standard I/O using `FastMCP`.
* [`agent.py`](./agent.py): Declarative ADK agent definition exporting `root_agent` equipped with `McpToolset`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner script testing the MCP handshake and tool invocation offline.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-advanced` directory:
```bash
adk web
```
Select **`mcp_00_client_toolset`** in your browser and ask:
```text
If I deposit $20,000 in a certificate of deposit at 5.2% interest for 3 years, how much will I have?
```

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script in your terminal:
```bash
cd mcp_00_client_toolset
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK MCP Integration](https://adk.dev/integrations/mcp/)
* [Model Context Protocol Specification](https://modelcontextprotocol.io/)
* [FastMCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
