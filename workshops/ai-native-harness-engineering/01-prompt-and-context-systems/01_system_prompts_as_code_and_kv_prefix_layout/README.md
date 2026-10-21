# 🧪 Lesson 01.1 — System Prompts as Code & 64-Token KV Prefix Cache Layout

> **Module:** [Module 01: Prompt & Context Systems for AI-Native Harnesses](../README.md) | **Lecture:** [01_prompt_and_context_engineering_at_scale.md](../../lectures/01_prompt_and_context_engineering_at_scale.md) | **Cheatsheet:** [05_latency_cost_caching_and_model_routing_finops.md](../../cheatsheets/05_latency_cost_caching_and_model_routing_finops.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Static-prefix-first prompt compilation (`Identity -> Rules -> Sorted Tools -> Sorted Skill Index -> Dynamic Turn`) and 64-token SHA-256 block KV-cache alignment.
- **Primary Trade-Off:** Top-of-prompt dynamic timestamps (`0.0%` KV cache hit rate) vs. Static-Prefix-First layout (`>80%` KV cache hit rate & up to `90%` cached input token discount).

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
| **Google Antigravity Rules & Prompt Context** | [https://antigravity.google/docs/rules-workflows](https://antigravity.google/docs/rules-workflows) |
| **Gemini Context Caching Guide** | [https://ai.google.dev/gemini-api/docs/caching](https://ai.google.dev/gemini-api/docs/caching) |
