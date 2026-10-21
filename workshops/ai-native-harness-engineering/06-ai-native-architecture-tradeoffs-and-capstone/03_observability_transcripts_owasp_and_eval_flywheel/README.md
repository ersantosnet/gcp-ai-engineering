# 🧪 Lesson 06.3 — Transcript Auditing (`transcript.jsonl`), OpenTelemetry Spans & OWASP Agentic Gates

> **Module:** [Module 06: AI-Native Application Architecture, Pareto Tradeoffs & SpecForge Capstone](../README.md) | **Lecture:** [06_architecting_ai_native_applications_and_pareto_tradeoffs.md](../../lectures/06_architecting_ai_native_applications_and_pareto_tradeoffs.md) | **Cheatsheet:** [01_master_8_primitive_decision_matrix.md](../../cheatsheets/01_master_8_primitive_decision_matrix.md)

---

## 1. Engineering Objective & Architectural Trade-Off

- **Core Build:** Parsing `.system_generated/logs/transcript.jsonl` (`truncated_fields`), correlating OpenTelemetry GenAI spans (`assistToken`), and enforcing OWASP Agentic Top 10 (`ASI02`, `ASI03`, `ASI08`, `ASI10`) CI regression gates.
- **Primary Trade-Off:** Ad-hoc manual spot checks vs. automated trajectory & rubric CI gates verifying reduced retries and zero security regressions.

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
| **Gemini Enterprise Traces & Spans** | [https://docs.cloud.google.com/gemini/enterprise/docs/access-traces-and-spans](https://docs.cloud.google.com/gemini/enterprise/docs/access-traces-and-spans) |
| **Google Cloud Model Armor Monitoring** | [https://docs.cloud.google.com/model-armor/monitoring-dashboard](https://docs.cloud.google.com/model-armor/monitoring-dashboard) |
