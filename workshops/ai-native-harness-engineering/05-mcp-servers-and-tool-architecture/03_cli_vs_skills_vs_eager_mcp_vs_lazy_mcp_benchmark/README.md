# 🧪 Lesson 05.3 — 4-Way Benchmark: Sandboxed CLI vs. `SKILL.md` vs. Eager MCP vs. Lazy MCP

> **Module:** [Module 05: Model Context Protocol (MCP) Servers, Tradeoffs & Enterprise Governance](../README.md) | **Lecture:** [05_mcp_servers_transports_and_enterprise_governance.md](../../lectures/05_mcp_servers_transports_and_enterprise_governance.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Head-to-head quantitative benchmark comparing **(A) Sandboxed CLI + Unix pipes**, **(B) `SKILL.md` + `scripts/`**, **(C) Eager 40-tool MCP**, and **(D) Lazy MCP (`call_mcp_tool` schema on demand)**.
- **Primary Trade-Off:** Turn-0 token overhead (`140` vs. `168` vs. `32,400` vs. `640` tokens), Unix pipe composability (`a | b`), and cross-org OAuth governance.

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
| **MCP Tools Concept Guide** | [https://modelcontextprotocol.io/docs/concepts/tools](https://modelcontextprotocol.io/docs/concepts/tools) |
| **Agent Skills Using Scripts** | [https://agentskills.io/skill-creation/using-scripts](https://agentskills.io/skill-creation/using-scripts) |
