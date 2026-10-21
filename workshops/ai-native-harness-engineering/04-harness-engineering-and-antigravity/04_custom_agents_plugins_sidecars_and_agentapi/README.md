# 🧪 Lesson 04.4 — Custom Agents, Plugin Bundles (`plugin.json`), Runnable UI Sidecars & `agentapi`

> **Module:** [Module 04: Harness Engineering & Google Antigravity Internals](../README.md) | **Lecture:** [04_harness_engineering_and_antigravity_internals.md](../../lectures/04_harness_engineering_and_antigravity_internals.md) | **Cheatsheet:** [04_antigravity_discovery_precedence_and_20k_budgets.md](../../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Authoring Markdown custom agents (`# ` H1 section splitting) vs. declarative `config.yaml`, enforcing `plugin.json` collision rules, and launching runnable AuxPane **UI Sidecars** (`sidecar.json` + `ANTIGRAVITY_SIDECAR_WEB_PORT` + `agentapi`).
- **Primary Trade-Off:** Markdown custom agents (fast authoring) vs. declarative `config.yaml` (strict tool/MCP wiring); AuxPane Sidecar vs. standalone web app.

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
| **Google Antigravity Implementation Plans** | [https://antigravity.google/docs/implementation-plan](https://antigravity.google/docs/implementation-plan) |
| **Google Antigravity Walkthroughs** | [https://antigravity.google/docs/walkthrough](https://antigravity.google/docs/walkthrough) |
