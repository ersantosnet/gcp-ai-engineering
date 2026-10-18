# Systematic Evaluation with `AgentEvaluator` (Evals Beyond Vibes)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Systematic Evaluation with `AgentEvaluator` (Evals Beyond Vibes)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Systematic Evaluation with `AgentEvaluator` (Evals Beyond Vibes)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Systematic Evaluation with `AgentEvaluator` (Evals Beyond Vibes)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Optimize** — Replacing manual "vibes-based" testing with automated, programmatic evaluation harnesses assessing tool trajectory accuracy, rubric compliance, and hallucination rates.

---

## 🎯 Architectural Purpose

In production AI engineering, evaluating conversational agents requires objective, repeatable metrics:
1. **Tool Trajectory Fidelity**: Did the agent invoke the correct tool with valid schema parameters in the correct sequence?
2. **Semantic Rubric Compliance**: Did the agent satisfy specific business rules and policy constraints?
3. **Factual Grounding vs. Hallucination**: Are claims strictly anchored in tool outputs rather than speculative hallucinations?
4. **CI/CD Quality Gates**: Can Pull Requests automatically execute regression suites against gold-standard evaluation datasets?

Google ADK provides `AgentEvaluator`, an evaluation framework that executes test sets against agents and scores performance using both deterministic trajectory matching and LLM-as-a-judge rubrics.

---

## 🏗️ Architecture & Evaluation Flow

```mermaid
flowchart TD
    subgraph Input ["1. Gold Standard Input"]
        DS["eval_dataset.json<br/>(EvalSet with Invocation test cases)"]
    end

    subgraph Harness ["2. ADK Evaluation Harness"]
        AE["AgentEvaluator / Test Harness"]
        Runner["ADK Runner Instance"]
        Agent["SRE Target Agent"]
    end

    subgraph Scoring ["3. Quality Evaluation Engines"]
        Trajectory["Tool Trajectory Scorer<br/>(Precision & Recall vs Expected Tools)"]
        Judge["LLM-as-a-Judge<br/>(Rubric Compliance & Factual Grounding)"]
        Safety["Safety Scorer<br/>(Policy & Harm Detection)"]
    end

    subgraph Output ["4. Quality Gates & Scorecards"]
        Report["Evaluation Scorecard<br/>(PASS / FAIL Badges)"]
        CI["CI/CD Gate<br/>(Block PR on Regression)"]
    end

    DS --> AE
    AE --> Runner
    Runner --> Agent
    Agent --> Trajectory
    Agent --> Judge
    Agent --> Safety
    Trajectory --> Report
    Judge --> Report
    Safety --> Report
    Report --> CI
```

---

## 🔍 Prebuilt Evaluation Metrics Breakdown

| Metric Constant | Category | Measurement Target |
|---|---|---|
| `PrebuiltMetrics.TOOL_TRAJECTORY_AVG_SCORE` | Deterministic | Percentage of expected tool calls successfully invoked with exact parameters. |
| `PrebuiltMetrics.RUBRIC_BASED_FINAL_RESPONSE_QUALITY_V1` | LLM Judge | Semantic alignment of the model response against defined rubric criteria. |
| `PrebuiltMetrics.HALLUCINATIONS_V1` | Factuality | Percentage of ungrounded or contradictory claims relative to tool outputs. |
| `PrebuiltMetrics.SAFETY_V1` | Policy | Assessment against Google Cloud responsible AI safety benchmarks. |
| `PrebuiltMetrics.MULTI_TURN_TOOL_USE_QUALITY_V1` | Multi-Turn | Evaluation of contextual tool invocation across chained conversational turns. |

---

## 💻 Code Walkthrough

### 1. Evaluation Dataset (`eval_dataset.json`)
Structured standard schema defining input turns and expected outputs:

```json
{
  "eval_set_id": "cloud_sre_eval_set_01",
  "name": "Cloud SRE Automated Incident Response Evaluation",
  "eval_cases": [
    {
      "eval_id": "case_01_metrics_inspection",
      "conversation": [
        {
          "invocation_id": "inv_01",
          "user_content": {
            "role": "user",
            "parts": [{"text": "What is the error rate for payment-gateway in us-central1?"}]
          }
        }
      ]
    }
  ]
}
```

### 2. Standalone Verification Runner (`agent_noweb.py`)
Loads `eval_dataset.json`, validates with `EvalSet`, runs test cases through the runner, computes trajectory accuracy, and prints a structured Markdown scorecard.

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable evaluation scorecard
uv run python agent_noweb.py

# Option B: Run via ADK CLI Evaluation Harness
adk eval agent.py eval_dataset.json
```

---

## 🔗 Official Documentation Links

- [Google ADK Agent Evaluation Guide](https://adk.dev/)
- [LLM-as-a-Judge Evaluation Methodology](https://cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-overview)
- [Vertex AI Gen AI Evaluation Service](https://cloud.google.com/vertex-ai/docs/evaluation/introduction)
