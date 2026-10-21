# 🧪 Lesson 05.4 — Enterprise MCP Security: Tool Poisoning, Rug Pulls, Federated Query & Agent Gateway

> **Module:** [Module 05: Model Context Protocol (MCP) Servers, Tradeoffs & Enterprise Governance](../README.md) | **Lecture:** [05_mcp_servers_transports_and_enterprise_governance.md](../../lectures/05_mcp_servers_transports_and_enterprise_governance.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Defending against MCP tool-description poisoning, post-approval schema rug pulls (SHA-256 pinning), and confused-deputy attacks via OAuth 2.1 elicitation, zero-copy **Federated Query Mode** (`BigQuery`/`Spanner`/`Cloud SQL`/`AlloyDB`), and **Agent Gateway** SPIFFE ABAC (`5,000` resources).
- **Primary Trade-Off:** Ambient local developer credentials vs. per-user OAuth 2.1 delegation + Agent Gateway SPIFFE ABAC + Model Armor inline inspection.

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
| **MCP Authorization Specification** | [https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization](https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization) |
| **MCP Security Best Practices** | [https://modelcontextprotocol.io/specification/2025-06-18/basic/security_best_practices](https://modelcontextprotocol.io/specification/2025-06-18/basic/security_best_practices) |
