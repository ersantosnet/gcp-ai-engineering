# Module 03: The Quality Flywheel & Systematic Evaluations


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 03: The Quality Flywheel & Systematic Evaluations** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 03: The Quality Flywheel & Systematic Evaluations**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 03: The Quality Flywheel & Systematic Evaluations**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

This module covers **Phase 4 (Evaluate)**: building automated evaluation suites, running inference traces, grading with LLM-as-a-judge, analyzing failure modes, and optimizing prompts with `agents-cli eval`.

---

## 🎯 Concepts Covered

1. **The 5-Stage Quality Flywheel**:
   `Data` ──> `Inference` ──> `Grade` ──> `Analyze` ──> `Optimize`
2. **Canonical Evaluation Datasets (`tests/eval/datasets/*.json`)**:
   Declaring structured inputs, expected tool trajectories, and golden outputs.
3. **Prebuilt Metrics & LLM-as-a-Judge**:
   Scoring tool arguments, trajectory order, and rubric compliance.
4. **Failure Analysis & Regression Diffing**:
   Comparing candidate scores against baseline results (`agents-cli eval compare`).

---

## 🚀 Hands-On Commands

### 1. Run Complete Evaluation (Generate + Grade)
```bash
agents-cli eval run
```

### 2. Compare Against a Baseline Result
```bash
agents-cli eval compare artifacts/grade_results/baseline.json artifacts/grade_results/candidate.json
```

### 3. Cluster Failure Modes
```bash
agents-cli eval analyze --eval-result artifacts/grade_results/latest.json
```

### 4. Auto-Tune Prompt (ADK GEPA)
```bash
agents-cli eval optimize
```

### 5. Run Offline Evaluation Simulation
```bash
uv run python agent_noweb.py
```
