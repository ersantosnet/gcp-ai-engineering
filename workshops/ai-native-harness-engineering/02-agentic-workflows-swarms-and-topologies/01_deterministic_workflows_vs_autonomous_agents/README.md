# 🧪 Lesson 02.1 — Deterministic DAG Workflows vs. Autonomous ReAct Agents ($p^k$ Law)

> **Module:** [Module 02: Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols](../README.md) | **Lecture:** [02_agentic_workflows_subagents_swarms_and_protocols.md](../../lectures/02_agentic_workflows_subagents_swarms_and_protocols.md) | **Cheatsheet:** [03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md](../../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Comparing pure Python pipelines, ADK 2.x graph `Workflow`s (`FunctionNode`, `AgentNode`, `JoinNode`), and bounded ReAct `LlmAgent`s with compounding error math ($p^k$) and SHA-256 idempotency keys.
- **Primary Trade-Off:** Predictable DAG `Workflow`s (`80%` enterprise sweet spot, `<2s` p99) vs. open-ended autonomous loops (`20%` novel discovery tasks).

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
| **Google ADK Workflows & Agents** | [https://google.github.io/adk-docs/](https://google.github.io/adk-docs/) |
| **Google Antigravity Agent Modes** | [https://antigravity.google/docs/agent-modes-settings](https://antigravity.google/docs/agent-modes-settings) |
