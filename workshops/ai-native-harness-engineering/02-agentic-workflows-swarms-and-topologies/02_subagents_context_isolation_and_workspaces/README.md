# 🧪 Lesson 02.2 — Subagent Context Isolation, Model Tiering & Workspace Modes

> **Module:** [Module 02: Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols](../README.md) | **Lecture:** [02_agentic_workflows_subagents_swarms_and_protocols.md](../../lectures/02_agentic_workflows_subagents_swarms_and_protocols.md) | **Cheatsheet:** [03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md](../../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Delegating noisy exploration to isolated subagents (`invoke_subagent`), routing across `gemini-3.5-flash-lite` / `gemini-3.8-flash` / `gemini-4-argon`, and isolating workspaces (`inherit`, `share`, `branch`) within enterprise quotas (`100` nodes, `1`-level depth, `50` subagents).
- **Primary Trade-Off:** Quadratic token growth in a single monolithic agent vs. isolated subagent context windows with structured synthesis handoffs.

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
| **Google Antigravity Agent Manager** | [https://antigravity.google/docs/agent-manager](https://antigravity.google/docs/agent-manager) |
| **Google Antigravity Models Guide** | [https://antigravity.google/docs/models](https://antigravity.google/docs/models) |
