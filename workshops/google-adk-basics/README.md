# 🎓 Google ADK: The Ultimate Agent Engineering Workshop 🚀

Welcome! You are about to master the **Google Agent Development Kit (ADK)**, a powerful framework for building, running, and scaling AI agents with Gemini.

---

## 🌟 What is Google ADK?

Google ADK is designed to make agent development intuitive, structured, and production-ready. Whether you are building a simple conversational assistant or a complex multi-agent system with real-time tool access and database persistence, ADK provides the primitives you need.

---

## 🗺️ The Learning Journey

Every lesson follows a **dual-entry design**:
* **`agent.py`**: A declarative definition exposing `root_agent` for the interactive Web UI (`adk web`).
* **`agent_noweb.py`**: A self-contained programmatic runner script using `Runner` + `SessionService` to test directly via terminal (`uv run python agent_noweb.py`).

| Step | Lesson | Folder | Focus |
| :---: | :--- | :--- | :--- |
| **0** | **Hello, Agent!** | [`simple_agent_00`](./simple_agent_00/README.md) | Basic agent definition and instructions. |
| **1** | **Bringing it to Life** | [`simple_agent_01_noweb`](./simple_agent_01_noweb/README.md) | Running agents offline and managing in-memory conversation sessions. |
| **2** | **Structured Input** | [`schema_01_input`](./schema_01_input/README.md) | Using Pydantic schemas to define strict agent input contracts. |
| **3** | **Structured Output** | [`schema_00_output`](./schema_00_output/README.md) | Forcing agents to return data in specific JSON schemas and saving via `output_key`. |
| **4** | **The Full Schema** | [`schema_02_input_output`](./schema_02_input_output/README.md) | Combining input and output schemas for deterministic agents. |
| **5** | **Native Python Tools** | [`tools_00_functiontool`](./tools_00_functiontool/README.md) | Equipping agents with Python functions via automatic schema extraction. |
| **6** | **Agents as Tools** | [`tools_01_agenttool`](./tools_01_agenttool/README.md) | Multi-agent collaboration by wrapping a specialized agent as an `AgentTool`. |
| **7** | **Built-in Google Search** | [`tools_02_builtin_search`](./tools_02_builtin_search/README.md) | Zero-code web grounding using ADK's built-in `google_search` tool. |
| **8** | **Session State & Templating** | [`state_00_session_state`](./state_00_session_state/README.md) | Reading `{key}` dynamically from `session.state` and mutating state via tools. |
| **9** | **Persistent Database Sessions** | [`sessions_00_database`](./sessions_00_database/README.md) | Durably storing conversation history in SQLite across process restarts. |
| **10** | **Local Superpowers (MCP)** | [`mcp_server_00_custom`](./mcp_server_00_custom/README.md) | Connecting to local Model Context Protocol tools via Stdio. |
| **11** | **Going Remote (SSE)** | [`mcp_server_01_remote_sse`](./mcp_server_01_remote_sse/README.md) | Connecting to remote MCP tools via Server-Sent Events. |
| **12** | **The Modern Standard (HTTP)** | [`mcp_server_02_remote_streamablehttp`](./mcp_server_02_remote_streamablehttp/README.md) | Modern remote tool integration using Streamable HTTP. |

---

## 🛠️ Prerequisites

Before you begin, ensure you have:
* Python 3.10+ installed (managed with `uv`).
* Application Default Credentials (ADC) or a valid API key:
  ```bash
  gcloud auth application-default login
  ```
  *(Or set `GOOGLE_GENAI_USE_VERTEXAI=FALSE` and `GOOGLE_API_KEY=your_key` in `.env`)*

---

## 🚀 Running Any Lesson

You can run any lesson in two ways:

### Option A: Interactive Web UI
From the `google-adk-basics` directory:
```bash
adk web
```
Open the printed URL in your browser to test and inspect the agent.

### Option B: Standalone Terminal Runner
Navigate into any lesson folder and run its `agent_noweb.py`:
```bash
cd schema_00_output
uv run python agent_noweb.py
```
