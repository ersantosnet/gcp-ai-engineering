# 🏛️ Lesson 01.3: Headless Scheduled Notebooks (`NotebookExecutionJob`) vs. Pipelines & Composer

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Many data science teams prototype in `.ipynb` notebooks and need an immediate path to recurring automation before refactoring into full multi-step KFP pipelines. Agent Platform's `NotebookExecutionJob` executes parameterized notebooks headlessly on ephemeral compute and archives output notebooks to Cloud Storage.

---

## 🎯 Learning Objectives

By completing **Lesson 01.3: Headless Scheduled Notebooks (`NotebookExecutionJob`) vs. Pipelines & Composer**, you will be able to:
1. **Compare All Platform Options ("More Than One Way To Do It"):** Analyze the architectural trade-offs, p99 latency SLAs, throughput ceilings, and monthly cost models across all 3 options on **Gemini Enterprise Agent Platform**.
2. **Write Production SDK Configurations:** Implement clean `google.cloud.aiplatform` and `kfp` configurations via [`demo.py`](./demo.py) and [`demo.ipynb`](./demo.ipynb).
3. **Verify Architectural Decisions Quantitatively:** Complete the hands-on engineering challenge in [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py).

---

## 🛠️ Required Resources & Prerequisites

- **Local Simulation Mode (`--dry-run` Default — 100% Free):**
  - Python `3.11+` (`pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` locally without incurring cloud billing.
- **Live Google Cloud Mode (`--live` Optional):**
  - GCP Project with `aiplatform.googleapis.com` enabled and Application Default Credentials (`gcloud auth application-default login`).

---

## 🏛️ Architectural Topology & Decision Flow

```mermaid
flowchart TD
    DEC["Architectural Decision:<br/>01.3"] --> OPT1["Option 1:<br/>Headless `NotebookExecutionJob` + `Schedule`"]
    DEC["Architectural Decision:<br/>01.3"] --> OPT2["Option 2:<br/>Agent Platform Pipelines (`KFP v2` `@dsl.pipeline`)"]
    DEC["Architectural Decision:<br/>01.3"] --> OPT3["Option 3:<br/>Cloud Composer (`PapermillOperator` on Airflow)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Headless `NotebookExecutionJob` + `Schedule`** | `aiplatform.NotebookExecutionJob` | 1–2 min ephemeral spin-up | Billed only for exact notebook runtime duration | Zero refactoring from `.ipynb`, saves rendered output `.ipynb` with charts/tables to GCS for audit | Single monolithic step—no per-cell caching or multi-machine DAG branching | Scheduled weekly EDA reports, lightweight retraining notebooks & data quality audits |
| **Agent Platform Pipelines (`KFP v2` `@dsl.pipeline`)** | `aiplatform.PipelineJob` | Per-component container spin-up | $0.03 per pipeline run + step compute | Step-level artifact caching, independent CPU/GPU per step, full `ML Metadata` lineage graph | Requires modularizing notebook cells into `@dsl.component` Python functions | Production multi-stage ML training, evaluation & champion/challenger deployment |
| **Cloud Composer (`PapermillOperator` on Airflow)** | Managed Apache Airflow on GKE | 5–15s task dispatch (warm GKE) | $300+/mo base Composer environment cost | Orchestrates notebooks alongside dbt, Dataform, Spark, and external SaaS APIs | High base environment cost if only running a few weekly notebooks | Enterprise-wide cross-system ELT + ML orchestration |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

execution_job = aiplatform.NotebookExecutionJob.create(
    display_name="nightly-churn-feature-audit",
    notebook_runtime_template_resource_name=runtime_template.resource_name,
    gcs_notebook_source="gs://enterprise-mlops-staging/notebooks/churn_audit.ipynb",
    gcs_output_uri="gs://enterprise-mlops-staging/notebook-runs/",
    execution_timeout="3600s",
)
```

---

## 🧪 Hands-On Files in This Sub-Module

| File | Purpose | How to Run |
| :--- | :--- | :--- |
| **[`demo.py`](./demo.py)** | Quantitative Multi-Option Trade-Off Simulator, Headless Matplotlib Chart Generator & SDK Blueprint | `python3 demo.py --dry-run` |
| **[`demo.ipynb`](./demo.ipynb)** | Interactive Jupyter Notebook with Trade-Off DataFrames, Visualizations, `df_exercise` & `df_solution` | Open in Jupyter / Colab Enterprise / VS Code |
| **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py)** | Enterprise SLA & TCO Architecture Selection Challenge + Verified Reference Solution | `python3 solution.py` |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

| Documentation Guide / API Reference | Official URL |
| :--- | :--- |
| **Notebooks & Headless Execution Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/overview) |
| **Agent Platform Pipelines Introduction** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) |
| **Schedule a Pipeline or Execution Job** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/schedule-pipeline-run](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/schedule-pipeline-run) |
