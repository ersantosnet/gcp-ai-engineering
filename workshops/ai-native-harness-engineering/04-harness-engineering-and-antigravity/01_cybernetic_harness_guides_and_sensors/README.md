# 🧪 Lesson 04.1 — Cybernetic Harness Engineering: Feed-Forward Guides & Feedback Sensors

> **Module:** [Module 04: Harness Engineering & Google Antigravity Internals](../README.md) | **Lecture:** [04_harness_engineering_and_antigravity_internals.md](../../lectures/04_harness_engineering_and_antigravity_internals.md) | **Cheatsheet:** [04_antigravity_discovery_precedence_and_20k_budgets.md](../../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Implementing Martin Fowler & OpenAI's **Guides + Sensors** loop: turning recurring agent mistakes into fast (`<50ms`) custom AST/architectural linters that emit actionable self-healing remediation hints.
- **Primary Trade-Off:** Soft prompt reminders ('please follow conventions' — decays over turns) vs. deterministic environmental sensors (`100%` detection + closed-loop self-repair).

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
| **Google Antigravity Agent Architecture** | [https://antigravity.google/docs/agent](https://antigravity.google/docs/agent) |
| **Google Antigravity Rules & Workflows** | [https://antigravity.google/docs/rules-workflows](https://antigravity.google/docs/rules-workflows) |
