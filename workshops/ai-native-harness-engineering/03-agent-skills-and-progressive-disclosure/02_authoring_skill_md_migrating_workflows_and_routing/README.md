# 🧪 Lesson 03.2 — Authoring `SKILL.md`, Migrating Legacy Workflows & Routing Precision/Recall

> **Module:** [Module 03: Agent Skills (`SKILL.md`) & 3-Tier Progressive Disclosure](../README.md) | **Lecture:** [03_agent_skills_standard_and_progressive_disclosure.md](../../lectures/03_agent_skills_standard_and_progressive_disclosure.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Idempotent migration from deprecated `.agents/workflows/*.md` to `<workspace>/.agents/skills/<name>/SKILL.md` (and global `~/.gemini/config/workflows/*.md` $\to$ `~/.gemini/config/skills/<name>/SKILL.md`) plus evaluating `description` trigger precision/recall (`F1`) across a confusion matrix (within the `20` skills/node quota).
- **Primary Trade-Off:** Broad, vague skill descriptions (high false-positive context pollution) vs. overly narrow descriptions (false-negative misses).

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
| **Optimizing Skill Descriptions** | [https://agentskills.io/skill-creation/optimizing-descriptions](https://agentskills.io/skill-creation/optimizing-descriptions) |
| **Evaluating Agent Skills** | [https://agentskills.io/skill-creation/evaluating-skills](https://agentskills.io/skill-creation/evaluating-skills) |
