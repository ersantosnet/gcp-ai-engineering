# 🧪 Lesson 03.3 — Executable Skills (`scripts/`), ADK `SkillToolset`, `agent_skill` BUILD & Sandboxing

> **Module:** [Module 03: Agent Skills (`SKILL.md`) & 3-Tier Progressive Disclosure](../README.md) | **Lecture:** [03_agent_skills_standard_and_progressive_disclosure.md](../../lectures/03_agent_skills_standard_and_progressive_disclosure.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Mounting `harness_pack/skills/` into Google ADK `SkillToolset` (`list_skills`, `load_skill`, `load_skill_resource`, `run_skill_script`), generating `agent_skill` `BUILD` rules, and isolating script execution in **Agent Sandbox** microVMs (`PYTHON_DATA_SCIENCE`, `SHELL`).
- **Primary Trade-Off:** Declarative Markdown-only skills (`0` code execution risk) vs. script-backed skills (`100%` deterministic math/validation inside a microVM sandbox).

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
| **Using Scripts in Agent Skills** | [https://agentskills.io/skill-creation/using-scripts](https://agentskills.io/skill-creation/using-scripts) |
| **Adding Skills Support to Clients** | [https://agentskills.io/client-implementation/adding-skills-support](https://agentskills.io/client-implementation/adding-skills-support) |
