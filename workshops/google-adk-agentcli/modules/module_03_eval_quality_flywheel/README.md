# Module 03: The Quality Flywheel & Systematic Evaluations


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Module 03: The Quality Flywheel & Systematic Evaluations** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Module 03: The Quality Flywheel & Systematic Evaluations**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 03: The Quality Flywheel & Systematic Evaluations**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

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
