# 🧪 Lesson 03.4 — Governing Skills & Tainted-Context Defense (`DRY_RUN` -> `DENY` Policy Engine)

> **Module:** [Module 03: Agent Skills (`SKILL.md`) & 3-Tier Progressive Disclosure](../README.md) | **Lecture:** [03_agent_skills_standard_and_progressive_disclosure.md](../../lectures/03_agent_skills_standard_and_progressive_disclosure.md) | **Cheatsheet:** [02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md](../../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Enforcing **Semantic Governance Policy Engine** Natural Language Constraints (`NLC`) that audit (`DRY_RUN`) and block (`DENY`) dynamic `load_skill` calls whenever conversation history is tainted by untrusted external inputs.
- **Primary Trade-Off:** Unrestricted dynamic skill loading vs. taint-aware policy enforcement validated via `DRY_RUN` shadow rollouts.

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
| **Agent Skills Best Practices** | [https://agentskills.io/skill-creation/best-practices](https://agentskills.io/skill-creation/best-practices) |
| **Google Antigravity Allowlist & Denylist** | [https://antigravity.google/docs/allowlist-denylist](https://antigravity.google/docs/allowlist-denylist) |
