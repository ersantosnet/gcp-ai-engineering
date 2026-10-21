# 🧪 Lesson 04.2 — Antigravity 7-Level Rules Hierarchy, `24KB` Cap & `20,000`-Token Budget Engine

> **Module:** [Module 04: Harness Engineering & Google Antigravity Internals](../README.md) | **Lecture:** [04_harness_engineering_and_antigravity_internals.md](../../lectures/04_harness_engineering_and_antigravity_internals.md) | **Cheatsheet:** [04_antigravity_discovery_precedence_and_20k_budgets.md](../../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Simulating Antigravity's exact 7-level discovery order (`Personal -> Workspace walk-up -> Shared -> rules.json -> Global`), `always_on` vs. `model_decision`, the `24,000`-byte file cap, and automatic pointer demotion when `always_on` rules exceed `20,000` tokens.
- **Primary Trade-Off:** `always_on` rules (guaranteed Turn-0 visibility, consumes `20k` budget) vs. directory-scoped `AGENTS.md` and `model_decision` rules (`~35` index tokens).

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
| **Google Antigravity Rules Documentation** | [https://antigravity.google/docs/rules-workflows](https://antigravity.google/docs/rules-workflows) |
| **Google Antigravity Get Started** | [https://antigravity.google/docs/get-started](https://antigravity.google/docs/get-started) |
