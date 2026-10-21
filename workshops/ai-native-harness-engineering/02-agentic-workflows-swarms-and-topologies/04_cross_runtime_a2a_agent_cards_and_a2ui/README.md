# 🧪 Lesson 02.4 — Cross-Runtime A2A (`AgentCard` + SPIFFE) & Declarative `A2UI (v0.8/v0.9)`

> **Module:** [Module 02: Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols](../README.md) | **Lecture:** [02_agentic_workflows_subagents_swarms_and_protocols.md](../../lectures/02_agentic_workflows_subagents_swarms_and_protocols.md) | **Cheatsheet:** [03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md](../../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Connecting distributed microservices via the Agent2Agent (`A2A`) protocol (`AgentCard`, SPIFFE `principal://...`) and rendering safe declarative UIs via **A2UI (`v0.8`/`v0.9`)** Basic (`Row`, `Column`, `Card`, `Modal`, `Tabs`, `ChoicePicker`) and Material (`MaterialCard`, `MaterialDialog`, `MaterialTable`) catalogs.
- **Primary Trade-Off:** In-process subagent calls (`0` network overhead) vs. cross-team/cross-framework (`ADK <-> LangGraph`) process & IAM isolation with declarative A2UI surfaces.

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
| **Gemini Enterprise A2UI Agents Guide** | [https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents](https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents) |
| **Google ADK A2A Interoperability** | [https://google.github.io/adk-docs/](https://google.github.io/adk-docs/) |
