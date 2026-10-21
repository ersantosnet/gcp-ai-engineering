# 🧪 Lesson 06.1 — The 4-Plane AI-Native Architecture & Deterministic State Boundaries

> **Module:** [Module 06: AI-Native Application Architecture, Pareto Tradeoffs & SpecForge Capstone](../README.md) | **Lecture:** [06_architecting_ai_native_applications_and_pareto_tradeoffs.md](../../lectures/06_architecting_ai_native_applications_and_pareto_tradeoffs.md) | **Cheatsheet:** [01_master_8_primitive_decision_matrix.md](../../cheatsheets/01_master_8_primitive_decision_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Designing AI-native applications from scratch: pushing determinism to the boundaries, decoupling authoritative SQLite/Cloud SQL state from disposable LLM context projections, and emitting reversible state diffs.
- **Primary Trade-Off:** 'Chatbot bolted onto legacy CRUD' (chat history as database) vs. true AI-Native Architecture (authoritative state store + reversible artifacts).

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
| **Google Antigravity Overview** | [https://antigravity.google/docs/home](https://antigravity.google/docs/home) |
| **Google ADK Architecture Guide** | [https://google.github.io/adk-docs/](https://google.github.io/adk-docs/) |
