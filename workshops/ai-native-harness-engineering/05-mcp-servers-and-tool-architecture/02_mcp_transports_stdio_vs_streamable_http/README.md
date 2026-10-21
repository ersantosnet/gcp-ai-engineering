# 🧪 Lesson 05.2 — MCP Transports: Local `Stdio` vs. Stateless `Streamable HTTP` (`2026-07-28` Spec)

> **Module:** [Module 05: Model Context Protocol (MCP) Servers, Tradeoffs & Enterprise Governance](../README.md) | **Lecture:** [05_mcp_servers_transports_and_enterprise_governance.md](../../lectures/05_mcp_servers_transports_and_enterprise_governance.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Benchmarking local `stdio` pipes (`<1ms`, `stdout` corruption hazard) against remote **Stateless Streamable HTTP** (`/mcp`, `MCP-Protocol-Version`, `Mcp-Method`, `Mcp-Name`, `Mcp-Param-Region` headers) and `mcp_config.json`.
- **Primary Trade-Off:** Local `stdio` (`0` network setup, single-user) vs. Stateless `Streamable HTTP` (horizontal L7 load balancing, up to `100` MCP servers/agent).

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
| **MCP Transports Specification** | [https://modelcontextprotocol.io/specification/2025-06-18/basic/transports](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) |
| **Google Antigravity MCP Integration** | [https://antigravity.google/docs/mcp](https://antigravity.google/docs/mcp) |
