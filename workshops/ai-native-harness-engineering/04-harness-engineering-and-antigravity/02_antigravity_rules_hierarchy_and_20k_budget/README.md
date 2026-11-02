# 🧪 Lesson 04.2 — Antigravity 7-Level Rules Hierarchy, `.agents/` vs. `.gemini/`, `24KB` Cap & `20,000`-Token Budget Engine

> **Module:** [Module 04: Harness Engineering & Google Antigravity Internals](../README.md) | **Lecture:** [04_harness_engineering_and_antigravity_internals.md](../../lectures/04_harness_engineering_and_antigravity_internals.md) | **Cheatsheet:** [04_antigravity_discovery_precedence_and_20k_budgets.md](../../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Simulating Antigravity's exact 7-level discovery order (`Personal Repo Override -> Workspace .agents/ walk-up -> Repo Shared .agents/ -> .agents/rules.json -> Global ~/.gemini/config/`), classifying `.agents/` vs. `.gemini/` paths (`classify_customization_path`), enforcing the `24,000`-byte file cap, and simulating automatic pointer demotion when `always_on` rules exceed `20,000` tokens.
- **Primary Trade-Off:** `always_on` rules (guaranteed Turn-0 visibility, consumes `20k` budget) vs. directory-scoped `AGENTS.md` and `model_decision` rules (`~35` index tokens); native `.agents/` workspace folders vs. `.agents/{rules,skills}.json` cross-tool manifest bridging.

```mermaid
flowchart LR
    IN["Engineering Input & Constraints"] --> GUIDE["Feed-Forward Guide (.agents/rules/ & AGENTS.md)"]
    GUIDE --> EXEC["Bounded Execution (Model / Workflow / MCP)"]
    EXEC --> SENSOR["Deterministic Sensor (Hook / Linter / Gate)"]
    SENSOR --> OUT["Verified Production Artifact"]
```

---

## 2. `.agents/` vs. `.gemini/` in Google Antigravity

| Directory / File | Auto-Discovered? | Scope | Engineering Guidance |
| :--- | :---: | :--- | :--- |
| **`<workspace>/.agents/`** *(or legacy `.agent/`)* | ✅ **Yes** | Workspace / Project | Primary workspace directory for `rules/*.md`, `skills/<name>/SKILL.md`, `agents/*.md`, `plugins/<p>/plugin.json`, `hooks.json`, `mcp_config.json`, and `{rules,skills,agents,plugins}.json`. |
| **`<workspace>/AGENTS.md` or `GEMINI.md`** | ✅ **Yes** | Directory Walk-Up | Always-on Markdown rules scoped to the containing directory and its children. |
| **`<workspace>/.gemini/config.json`** | ✅ **Yes (Config Only)** | Workspace Repository Config | The **only** file Antigravity reads inside `<workspace>/.gemini/`; configures `{"personal_customization_dir": "path/to/users/{user}"}`. |
| **`<workspace>/.gemini/{rules,skills,agents,hooks.json}`** | ❌ **No** | Unscanned unless bridged | Ignored by Antigravity directory traversal. Bridge into Antigravity via `.agents/rules.json` and `.agents/skills.json` (`"entries": [{"path": "../.gemini/rules"}]`). |
| **`~/.gemini/config/`** & **`~/.gemini/GEMINI.md`** | ✅ **Yes** | Global (Machine-Wide) | Workstation-wide customizations applied across all projects on your machine. |

---

## 3. Hands-On Files in This Lesson

| File | Role | Execution Command |
| :--- | :--- | :--- |
| [`demo.py`](demo.py) | Runnable CLI simulation & assertion suite (`<2s` in `--dry-run`) | `../../.venv/bin/python demo.py --dry-run` |
| [`demo.ipynb`](demo.ipynb) | Interactive Jupyter Notebook walkthrough | Open in VS Code / JupyterLab |
| [`exercise.py`](exercise.py) | Hands-on engineering challenge stub (`TODO`) | `../../.venv/bin/python exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution with self-tests | `../../.venv/bin/python solution.py` |

---

## 4. Official Documentation & Specification Links

| Resource | Official Link |
| :--- | :--- |
| **Google Antigravity Rules Documentation** | [https://antigravity.google/docs/rules-workflows](https://antigravity.google/docs/rules-workflows) |
| **Google Antigravity Get Started** | [https://antigravity.google/docs/get-started](https://antigravity.google/docs/get-started) |
