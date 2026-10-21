# 🧪 Lesson 01.3 — Context Window Budgeting, Attention Rot & Reversible Compaction

> **Module:** [Module 01: Prompt & Context Systems for AI-Native Harnesses](../README.md) | **Lecture:** [01_prompt_and_context_engineering_at_scale.md](../../lectures/01_prompt_and_context_engineering_at_scale.md) | **Cheatsheet:** [05_latency_cost_caching_and_model_routing_finops.md](../../cheatsheets/05_latency_cost_caching_and_model_routing_finops.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Decoupling authoritative state from active context projections, modeling lost-in-the-middle recall decay, and comparing rolling `EventsCompactionConfig` against reversible artifact pointer offloading.
- **Primary Trade-Off:** Unbounded raw history (`O(L^2)` cost & attention rot) vs. lossy summarization (`EventsCompactionConfig`) vs. lossless artifact file pointers (`file:///...#L1-L50`).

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
| **Google Antigravity Artifacts Guide** | [https://antigravity.google/docs/artifacts](https://antigravity.google/docs/artifacts) |
| **Google ADK Context & Session Compaction** | [https://google.github.io/adk-docs/](https://google.github.io/adk-docs/) |
