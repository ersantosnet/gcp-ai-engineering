# 🧪 Lesson 03.1 — The Open `SKILL.md` Standard, Zip-Bomb Guards & 3-Tier Progressive Disclosure

> **Module:** [Module 03: Agent Skills (`SKILL.md`) & 3-Tier Progressive Disclosure](../README.md) | **Lecture:** [03_agent_skills_standard_and_progressive_disclosure.md](../../lectures/03_agent_skills_standard_and_progressive_disclosure.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Validating `SKILL.md` frontmatter (`name <= 64`, `description <= 1024`, SPDX `license`), archive security (`.zip < 10 MB`, compression ratio `<= 100`, `<= 8` levels, `0` symlinks), and 3-tier token disclosure (`~40` tok Turn-0 index).
- **Primary Trade-Off:** Eagerly pasting 40 runbooks into the system prompt (`65,680` tokens) vs. 3-tier progressive disclosure (`1,680` startup tokens — `95%` reduction).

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
| **Agent Skills Open Specification** | [https://agentskills.io/specification](https://agentskills.io/specification) |
| **Google Antigravity Skills Documentation** | [https://antigravity.google/docs/skills](https://antigravity.google/docs/skills) |
