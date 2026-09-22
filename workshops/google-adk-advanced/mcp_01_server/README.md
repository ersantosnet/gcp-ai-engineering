# 🛠️ Lesson: Creating an MCP Server in Google ADK


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson: Creating an MCP Server in Google ADK** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson: Creating an MCP Server in Google ADK**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson: Creating an MCP Server in Google ADK**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In lesson `mcp_00_client_toolset`, you learned how an ADK agent can consume external MCP servers. In this lesson, you will learn how to turn the tables: **building your own Model Context Protocol (MCP) server** to expose business tools and data sources to external AI ecosystems (including Claude Desktop, Cursor, Jetski, and other ADK agents).

---

## 🌟 Architecture & Protocol Flow

An MCP server translates Python business logic into the standardized Model Context Protocol JSON-RPC format over standard I/O (stdio) or HTTP/SSE:

```mermaid
sequenceDiagram
    autonumber
    actor Client as External MCP Client<br/>(Claude / Cursor / ADK Client)
    participant Server as FastMCP Server (server.py)
    participant DB as Customer Registry Mock DB

    Client->>Server: JSON-RPC initialize (protocol_version="2024-11-05")
    Server-->>Client: Handshake OK (ServerInfo, Capabilities)
    Client->>Server: JSON-RPC tools/list
    Server-->>Client: Available Tools: [lookup_customer, create_support_ticket]
    
    Client->>Server: JSON-RPC tools/call("lookup_customer", {"customer_id": "CUST-1001"})
    Server->>DB: Query account details
    DB-->>Server: {name: "Alice Johnson", tier: "Enterprise Platinum"}
    Server-->>Client: TextContent JSON result
```

---

## 🔑 Key Concepts

### 1. Declaring an MCP Server with `FastMCP`
Using ADK's dependency-abstracted `FastMCP` (supporting both MCP 1.x and 2.x):
```python
from google.adk.dependencies._mcp import FastMCP

mcp = FastMCP("EnterpriseCustomerService")

@mcp.tool()
def lookup_customer(customer_id: str) -> dict:
    """Looks up customer account details, tier, and open tickets."""
    # Logic here
    return {"status": "Active"}
```

### 2. Standard I/O Transport
Running over `stdio` allows the server to be spawned as a subprocess by any client without managing network ports:
```python
if __name__ == "__main__":
    mcp.run(transport="stdio")
```

### 3. Dual-Purpose Architecture
In production, your business tools should be decoupled so they can serve both:
* **Native ADK Agents**: Registered directly in `LlmAgent(tools=[...])`.
* **External MCP Clients**: Served via `mcp.run(transport="stdio")`.

---

## 📂 Code Structure

* [`server.py`](./server.py): MCP Server definition registering `@mcp.tool()` handlers over standard I/O.
* [`agent.py`](./agent.py): Native ADK agent exporting `root_agent` using the shared customer tools.
* [`agent_noweb.py`](./agent_noweb.py): Test script that connects as an external MCP client, tests handshake, lists tools, and executes a call via JSON-RPC.

---

## 🚀 How to Run

### 1. Test MCP Protocol Handshake & Tool Calls
Run the standalone tester script:
```bash
cd mcp_01_server
uv run python agent_noweb.py
```
This spawns `server.py`, connects as an MCP client over `stdio`, queries `list_tools()`, and invokes `lookup_customer()`.

### 2. Interactive Web UI (`adk web`)
From the `workshops/google-adk-advanced` folder:
```bash
adk web
```
Select **`mcp_01_server`** to test the native ADK agent interface.

---

## 📚 Official Documentation & References

* [Google ADK MCP Integrations](https://adk.dev/integrations/mcp/)
* [Model Context Protocol Specification](https://modelcontextprotocol.io/)
* [Building MCP Servers with Python](https://github.com/modelcontextprotocol/python-sdk)
