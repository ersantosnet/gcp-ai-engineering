# 🧪 Lesson 02.3 — Programmatic `run_workflow` (`parallel`, `best_of`, `verify`), Swarms & HITL

> **Module:** [Module 02: Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols](../README.md) | **Lecture:** [02_agentic_workflows_subagents_swarms_and_protocols.md](../../lectures/02_agentic_workflows_subagents_swarms_and_protocols.md) | **Cheatsheet:** [03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md](../../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Code-driven multi-agent orchestration via Antigravity `run_workflow` (`parallel`, `race`, `retry`, `best_of`, `verify`), shared-board `swarm` + stall monitor, and `RequestInput` / `Approval` HITL gates.
- **Primary Trade-Off:** Deterministic Python orchestration (`run_workflow`, zero extra user prompts) vs. asynchronous peer message-board coordination (`swarm`).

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

## 3. Sensor-Gated Multi-Model Best-of-N Evaluation (`flipEnabled` + FinOps Tie-Breaking)

1. **Deterministic Sensors Before LLM Judges:**
   - Any candidate model run (`ModelCandidateRun`) that fails unit tests (`tests_passed=False`) or AST/linter checks (`linter_clean=False`) is disqualified immediately—even if its prose or rubric score is `0.99`.
2. **Position-Flipped Pairwise Judging (`flipEnabled` / `flip_enabled=True`):**
   - Grounded in Gemini Enterprise Agent Platform's `PairwiseMetric` (`PairwiseChoice`: `BASELINE`, `CANDIDATE`, `TIE`), `evaluate_best_of_n_candidates()` computes the debiased consensus score `0.5 * (forward_rubric_score + flipped_rubric_score)`, measures `position_bias_delta`, and flags positional bias alerts (`> 0.15`).
3. **FinOps Cost Tie-Breaking:**
   - When surviving candidates finish within `tie_margin` (`0.015`), the evaluator selects the lower-cost, lower-latency model tier (`gemini-3.8-flash` over `gemini-4-argon`).

---

## 4. Official Documentation & Specification Links

| Resource | Official Link |
| :--- | :--- |
| **Google Antigravity Task Lists & Plans** | [https://antigravity.google/docs/task-list](https://antigravity.google/docs/task-list) |
| **Google Antigravity Agent Manager View** | [https://antigravity.google/docs/agent-manager](https://antigravity.google/docs/agent-manager) |
