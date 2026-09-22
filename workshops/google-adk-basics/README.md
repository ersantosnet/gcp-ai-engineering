# 🎓 Google ADK Basics: The Complete Agent Engineering Curriculum 🚀


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Google ADK Basics: The Complete Agent Engineering Curriculum 🚀** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Google ADK Basics: The Complete Agent Engineering Curriculum 🚀**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Google ADK Basics: The Complete Agent Engineering Curriculum 🚀**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to the **Google Agent Development Kit (ADK) Basics Workshop**! This hands-on curriculum guides you step-by-step from defining your very first minimal LLM agent to mastering typed schemas, native function tools, live search grounding, persistent database sessions, sandboxed Python code execution, Model Context Protocol (MCP) servers, and session artifacts.

---

## 🌟 Architecture & Design Philosophy

Every lesson in this workshop strictly follows the **Dual-Entry Standard**:
* **`agent.py`**: A declarative definition exposing `root_agent` for the interactive Web UI (`adk web`).
* **`agent_noweb.py`**: A self-contained, executable script using `Runner` + `SessionService` to test directly via terminal (`uv run python agent_noweb.py`).
* **`README.md`**: Complete conceptual explanation, Mermaid architecture diagram, code walkthrough, and verified official documentation links.

```mermaid
flowchart TD
    subgraph FOUNDATION["1. Core & Lifecycle"]
        L0["00. Hello, Agent! (simple_agent_00)"]
        L1["01. Bringing it to Life (simple_agent_01_noweb)"]
    end

    subgraph SCHEMAS["2. Structured Data Contracts"]
        L2["02. Structured Output (schema_00_output)"]
        L3["03. Structured Input (schema_01_input)"]
        L4["04. Full Schema Contracts (schema_02_input_output)"]
    end

    subgraph TOOLS["3. Native & Built-in Tools"]
        L5["05. Python Function Tools (tools_00_functiontool)"]
        L6["06. Agents as Tools (tools_01_agenttool)"]
        L7["07. Google Search Grounding (tools_02_builtin_search)"]
        L8["08. Sandboxed Code Execution (tools_03_code_execution)"]
    end

    subgraph MEMORY["4. State & Persistence"]
        L9["09. Session State & Templating (state_00_session_state)"]
        L10["10. Database Sessions (sessions_00_database)"]
    end

    subgraph MCP["5. Model Context Protocol"]
        L11["11. Local MCP via Stdio (mcp_server_00_custom)"]
        L12["12. Remote MCP via SSE (mcp_server_01_remote_sse)"]
        L13["13. Streamable HTTP (mcp_server_02_remote_streamablehttp)"]
    end

    subgraph CONFIG_ARTIFACTS["6. Configurations & Artifacts"]
        L14["14. Generation Parameters (config_00_generation_params)"]
        L15["15. Declarative YAML Config (config_01_declarative_yaml)"]
        L16["16. Dynamic Instructions (instruction_00_dynamic_callable)"]
        L17["17. Session Artifacts (artifacts_00_session_artifacts)"]
    end

    FOUNDATION --> SCHEMAS
    SCHEMAS --> TOOLS
    TOOLS --> MEMORY
    MEMORY --> MCP
    MCP --> CONFIG_ARTIFACTS
```

---

## 🗺️ The Complete 18-Lesson Curriculum

| # | Lesson Title | Folder | Focus & Core Mechanism |
| :---: | :--- | :--- | :--- |
| **00** | **Hello, Agent!** | [`simple_agent_00`](./simple_agent_00/README.md) | The minimal `LlmAgent` definition with name, model, and instructions. |
| **01** | **Bringing it to Life** | [`simple_agent_01_noweb`](./simple_agent_01_noweb/README.md) | Multi-turn conversation memory using `Runner` and `InMemorySessionService`. |
| **02** | **Structured Output** | [`schema_00_output`](./schema_00_output/README.md) | Enforcing JSON schemas with Pydantic and persisting via `output_key`. |
| **03** | **Structured Input** | [`schema_01_input`](./schema_01_input/README.md) | Client request validation using Pydantic `input_schema` to prevent bad calls. |
| **04** | **Full Schema Contracts** | [`schema_02_input_output`](./schema_02_input_output/README.md) | Deterministic end-to-end typed contracts combining input and output schemas. |
| **05** | **Python Function Tools** | [`tools_00_functiontool`](./tools_00_functiontool/README.md) | Automatic schema extraction from Python type hints and docstrings. |
| **06** | **Agents as Tools** | [`tools_01_agenttool`](./tools_01_agenttool/README.md) | Hierarchical multi-agent delegation wrapping specialist agents in `AgentTool`. |
| **07** | **Google Search Grounding** | [`tools_02_builtin_search`](./tools_02_builtin_search/README.md) | Real-time web grounding using ADK's built-in `google_search` tool. |
| **08** | **Sandboxed Code Execution** | [`tools_03_code_execution`](./tools_03_code_execution/README.md) | Zero-code Python sandbox execution via `BuiltInCodeExecutor` for exact math. |
| **09** | **Session State & Templating** | [`state_00_session_state`](./state_00_session_state/README.md) | Dynamic `{key}` instruction templating and mutating state via `ToolContext`. |
| **10** | **Database Persistence** | [`sessions_00_database`](./sessions_00_database/README.md) | Durably storing conversation history in SQLite using `DatabaseSessionService`. |
| **11** | **Local MCP Tools (Stdio)** | [`mcp_server_00_custom`](./mcp_server_00_custom/README.md) | Connecting to local FastMCP servers via Stdio JSON-RPC subprocesses. |
| **12** | **Remote MCP Tools (SSE)** | [`mcp_server_01_remote_sse`](./mcp_server_01_remote_sse/README.md) | Connecting to remote MCP services over Server-Sent Events (SSE). |
| **13** | **Streamable HTTP MCP** | [`mcp_server_02_remote_streamablehttp`](./mcp_server_02_remote_streamablehttp/README.md) | High-performance remote tool streaming using modern Streamable HTTP. |
| **14** | **Generation Parameters** | [`config_00_generation_params`](./config_00_generation_params/README.md) | Controlling sampling temperature, top_p, and token guardrails with `GenerateContentConfig`. |
| **15** | **Declarative YAML Config** | [`config_01_declarative_yaml`](./config_01_declarative_yaml/README.md) | Pure no-code declarative agent manifests using `root_agent.yaml`. |
| **16** | **Dynamic Instructions** | [`instruction_00_dynamic_callable`](./instruction_00_dynamic_callable/README.md) | Computing runtime instructions dynamically on every turn via Python callables. |
| **17** | **Session Artifacts** | [`artifacts_00_session_artifacts`](./artifacts_00_session_artifacts/README.md) | Efficiently loading uploaded documents and files into context with `load_artifacts`. |

---

## 🛠️ Prerequisites & Setup

1. **Python 3.10+ & uv**:
   Make sure dependencies are installed:
   ```bash
   uv sync
   ```

2. **Authentication**:
   Ensure Google Cloud Application Default Credentials (ADC) are active:
   ```bash
   gcloud auth application-default login
   ```
   *(Or set `GOOGLE_GENAI_USE_VERTEXAI=FALSE` and `GOOGLE_API_KEY=your_key` in `.env`)*

---

## 🚀 Running Any Lesson

You can run any lesson in two ways:

### Option A: Interactive Web UI
From the `workshops/google-adk-basics` directory:
```bash
adk web
```
Navigate to any lesson folder in your browser to inspect tools, chat, and view events live.

### Option B: Standalone Terminal Runner
Navigate into any lesson folder and run its `agent_noweb.py`:
```bash
cd tools_03_code_execution
uv run python agent_noweb.py
```

---

## ⏭️ Next Steps: Advance Your Skills!
- **[Intermediate Workshop](../google-adk-intermediate/README.md)**: Sequential agents, parallel fan-outs, looping agents, routing, lifecycle callbacks, and Human-in-the-Loop (HITL).
- **[Advanced Workshop](../google-adk-advanced/README.md)**: Task Mode contracts, custom `BaseAgent` subclasses, payload HITL approval, and distributed Agent2Agent (A2A) protocol servers and clients.
