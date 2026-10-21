# 🧪 Lesson 04.3 — Executable Lifecycle Hooks (`hooks.json`) Across All 6 Events & Sandbox Lints

> **Module:** [Module 04: Harness Engineering & Google Antigravity Internals](../README.md) | **Lecture:** [04_harness_engineering_and_antigravity_internals.md](../../lectures/04_harness_engineering_and_antigravity_internals.md) | **Cheatsheet:** [04_antigravity_discovery_precedence_and_20k_budgets.md](../../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Building and testing real protojson camelCase handlers for `SessionStart`, `PreInvocation`, `PreToolUse` (`allow`/`deny`/`ask`/`force_ask`/`overwrite`), `PostToolUse` (`overwriteResult`), `PostInvocation`, and `Stop` (`decision: continue` DoD gate) + prefix-matchable command lints.
- **Primary Trade-Off:** Cross-harness hook schema differences (Antigravity `overwriteResult` vs. Claude Code `additionalContext`) and shell `$(...)` chains breaking sandbox prefix-matching.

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
| **Google Antigravity Terminal Sandbox** | [https://antigravity.google/docs/sandbox](https://antigravity.google/docs/sandbox) |
| **Google Antigravity Terminal Guide** | [https://antigravity.google/docs/terminal](https://antigravity.google/docs/terminal) |
