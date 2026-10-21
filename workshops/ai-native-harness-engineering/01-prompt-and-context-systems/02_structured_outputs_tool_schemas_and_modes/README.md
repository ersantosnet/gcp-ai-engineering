# 🧪 Lesson 01.2 — Grammar-Constrained Outputs, Tool Schemas & Debiased Rubrics

> **Module:** [Module 01: Prompt & Context Systems for AI-Native Harnesses](../README.md) | **Lecture:** [01_prompt_and_context_engineering_at_scale.md](../../lectures/01_prompt_and_context_engineering_at_scale.md) | **Cheatsheet:** [05_latency_cost_caching_and_model_routing_finops.md](../../cheatsheets/05_latency_cost_caching_and_model_routing_finops.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Pydantic v2 grammar-constrained decoding (`response_schema`), docstring engineering for tool selection, function-calling modes (`AUTO`, `ANY`, `NONE`, `VALIDATED`), and position-debiased rubric evaluation.
- **Primary Trade-Off:** Fragile regex post-processing vs. grammar-constrained decoding (`100%` schema validity); single-order LLM judge bias vs. swap-debiased `(A,B) + (B,A)` consensus.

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
| **Gemini Structured Outputs Reference** | [https://ai.google.dev/gemini-api/docs/structured-output](https://ai.google.dev/gemini-api/docs/structured-output) |
| **Gemini Function Calling Modes** | [https://ai.google.dev/gemini-api/docs/function-calling](https://ai.google.dev/gemini-api/docs/function-calling) |
