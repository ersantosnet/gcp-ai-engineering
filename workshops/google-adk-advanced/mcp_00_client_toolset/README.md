# 🔌 Lesson: Model Context Protocol (MCP) Client (`McpToolset`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🔌 Lesson: Model Context Protocol (MCP) Client (`McpToolset`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🔌 Lesson: Model Context Protocol (MCP) Client (`McpToolset`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🔌 Lesson: Model Context Protocol (MCP) Client (`McpToolset`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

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
    model="gemini-3.8-flash",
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

* [Google ADK MCP Integration](https://adk.dev/mcp/)
* [Model Context Protocol Specification](https://modelcontextprotocol.io/)
* [FastMCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
