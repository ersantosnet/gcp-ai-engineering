# 🧪 Lesson 02.2 — Subagent Context Isolation, Model Tiering & Workspace Modes

> **Module:** [Module 02: Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols](../README.md) | **Lecture:** [02_agentic_workflows_subagents_swarms_and_protocols.md](../../lectures/02_agentic_workflows_subagents_swarms_and_protocols.md) | **Cheatsheet:** [03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md](../../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Delegating noisy exploration to isolated subagents (`invoke_subagent`), routing across `gemini-3.5-flash-lite` / `gemini-3.8-flash` / `gemini-4-argon`, and isolating workspaces (`inherit`, `share`, `branch`) within enterprise quotas (`100` nodes, `1`-level depth, `50` subagents).
- **Primary Trade-Off:** Quadratic token growth in a single monolithic agent vs. isolated subagent context windows with structured synthesis handoffs.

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

## 3. Multi-Model "Best of N" Routing in Google Antigravity

When comparing two or more distinct models on the same engineering task in Google Antigravity, choose the isolation pattern that matches your model target and mutation profile:

1. **Pattern 1 — Parallel `invoke_subagent` Branch Race (`Model="flash"` vs. `Model="pro"`):**
   - Use when comparing Antigravity subagent model tiers (`"flash_lite"`, `"flash"`, `"pro"`, `"inherit"`).
   - Set `Workspace="branch"` when candidates edit files or run builds so each model operates in an isolated clone (`Workspace="inherit"` is safe for read-only reviews).
2. **Pattern 2 — Agent Manager Conversation Forking (`/fork` + `New Worktree Mode` + `Split View`):**
   - Use when comparing **two specific named or cross-provider frontier models** in the Model Selector (e.g., **Gemini 3.1 Pro** vs. **Claude Sonnet 4.6**), since `invoke_subagent`'s `Model` parameter only accepts tier aliases.
   - Start or fork (`/fork` / `/branch`) each candidate in **`New Worktree Mode`** (`Shift+Cmd/Ctrl+Enter`) and open them side-by-side in **Split View** (each pane preserves its own Model Selector choice independently).

### Copy-Ready `.agents/skills/best-of-models/SKILL.md` Template

```markdown
---
name: best-of-models
description: >-
  Run a sensor-gated Best-of-N comparison across Antigravity model tiers (flash vs pro)
  in isolated branch workspaces and score surviving candidates with position-flipped judging.
---

# Multi-Model Best-of-N Playbook

1. Invoke Candidate A (`invoke_subagent`, `Model="flash"`, `Workspace="branch"`) and Candidate B (`invoke_subagent`, `Model="pro"`, `Workspace="branch"`) in parallel with the identical task prompt and test command.
2. Disqualify any candidate whose branch fails `pytest` or AST linter sensors.
3. Score surviving diffs in both `(A, B)` and `(B, A)` order (`flipEnabled` debiasing) and select the lower-cost tier on ties (`|Δ score| <= 0.015`).
```

---

## 4. Official Documentation & Specification Links

| Resource | Official Link |
| :--- | :--- |
| **Google Antigravity Agent Manager** | [https://antigravity.google/docs/agent-manager](https://antigravity.google/docs/agent-manager) |
| **Google Antigravity Models Guide** | [https://antigravity.google/docs/models](https://antigravity.google/docs/models) |
