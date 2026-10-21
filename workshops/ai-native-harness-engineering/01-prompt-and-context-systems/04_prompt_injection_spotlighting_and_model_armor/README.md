# 🧪 Lesson 01.4 — Indirect Prompt Injection, Nonce Spotlighting & Model Armor

> **Module:** [Module 01: Prompt & Context Systems for AI-Native Harnesses](../README.md) | **Lecture:** [01_prompt_and_context_engineering_at_scale.md](../../lectures/01_prompt_and_context_engineering_at_scale.md) | **Cheatsheet:** [05_latency_cost_caching_and_model_routing_finops.md](../../cheatsheets/05_latency_cost_caching_and_model_routing_finops.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Defending against indirect prompt injection in untrusted files/MCP payloads using cryptographic nonce spotlighting, CaMeL-style capability taint tracking, and Model Armor (`INSPECT_AND_BLOCK`, `FAIL_CLOSED`).
- **Primary Trade-Off:** Soft system-prompt warnings (easily bypassed) vs. deterministic capability taint gates blocking side-effect tools when untrusted data enters the context.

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
| **Google Cloud Model Armor Overview** | [https://docs.cloud.google.com/model-armor/overview](https://docs.cloud.google.com/model-armor/overview) |
| **Google Antigravity Strict Mode & Security** | [https://antigravity.google/docs/strict-mode](https://antigravity.google/docs/strict-mode) |
