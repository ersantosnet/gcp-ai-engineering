# 🧪 Lesson 06.2 — 8-Primitive Decision Matrix & Multi-Objective Pareto Tradeoff Simulator

> **Module:** [Module 06: AI-Native Application Architecture, Pareto Tradeoffs & SpecForge Capstone](../README.md) | **Lecture:** [06_architecting_ai_native_applications_and_pareto_tradeoffs.md](../../lectures/06_architecting_ai_native_applications_and_pareto_tradeoffs.md) | **Cheatsheet:** [01_master_8_primitive_decision_matrix.md](../../cheatsheets/01_master_8_primitive_decision_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Running `score_8_primitives`, `compute_pareto_frontier`, and `recommend_architecture` across p99 latency, monthly USD token cost, determinism, security blast radius, and $p^k$ pass rate.
- **Primary Trade-Off:** Navigating the 4D Latency–Cost–Reliability–Safety Pareto frontier under strict production SLA and FinOps constraints.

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
| **Google Antigravity Models & Performance** | [https://antigravity.google/docs/models](https://antigravity.google/docs/models) |
| **Gemini Enterprise Architecture Guides** | [https://docs.cloud.google.com/gemini/enterprise/docs](https://docs.cloud.google.com/gemini/enterprise/docs) |
