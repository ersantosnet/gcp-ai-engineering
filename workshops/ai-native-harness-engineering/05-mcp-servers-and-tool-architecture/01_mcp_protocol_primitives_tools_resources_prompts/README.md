# 🧪 Lesson 05.1 — MCP Protocol Primitives: Tools, Resources, Prompts, Roots, Sampling & Elicitation

> **Module:** [Module 05: Model Context Protocol (MCP) Servers, Tradeoffs & Enterprise Governance](../README.md) | **Lecture:** [05_mcp_servers_transports_and_enterprise_governance.md](../../lectures/05_mcp_servers_transports_and_enterprise_governance.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Building `harness_pack/mcp_server/server.py` with `FastMCP` and inspecting JSON-RPC 2.0 wire contracts across **Tools** (model-controlled), **Resources** (app-controlled URI context), **Prompts** (user-controlled), **Roots**, **Sampling**, and **Elicitation**.
- **Primary Trade-Off:** Exposing read-only reference data as an MCP **Resource** (`0` tool-choice confusion) vs. overloading MCP **Tools** for static lookups.

```mermaid
flowchart LR
    IN["Engineering Input & Constraints"] --> GUIDE["Feed-Forward Guide (Rules / Skills / Schema)"]
    GUIDE --> EXEC["Bounded Execution (Model / Workflow / MCP)"]
    EXEC --> SENSOR["Deterministic Sensor (Hook / Linter / Gate)"]
    SENSOR --> OUT["Verified Production Artifact"]
```

---

## 2. Hands-On Files in This Lesson

| File | Role | Execution Command |
| :--- | :--- | :--- |
| [`demo.py`](demo.py) | Runnable CLI simulation & assertion suite (`<2s` in `--dry-run`) | `../../.venv/bin/python demo.py --dry-run` |
| [`demo.ipynb`](demo.ipynb) | Interactive Jupyter Notebook walkthrough | Open in VS Code / JupyterLab |
| [`exercise.py`](exercise.py) | Hands-on engineering challenge stub (`TODO`) | `../../.venv/bin/python exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution with self-tests | `../../.venv/bin/python solution.py` |

---

## 3. Official Documentation & Specification Links

| Resource | Official Link |
| :--- | :--- |
| **MCP Architecture & Core Concepts** | [https://modelcontextprotocol.io/docs/concepts/architecture](https://modelcontextprotocol.io/docs/concepts/architecture) |
| **MCP Server Tools, Resources & Prompts** | [https://modelcontextprotocol.io/docs/concepts/tools](https://modelcontextprotocol.io/docs/concepts/tools) |
