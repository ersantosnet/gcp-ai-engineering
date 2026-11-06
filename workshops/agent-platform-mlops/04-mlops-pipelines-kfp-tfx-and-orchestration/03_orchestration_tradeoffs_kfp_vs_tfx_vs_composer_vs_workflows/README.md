# 🏛️ Lesson 04.3: Pipeline Orchestration Trade-Offs — Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows`

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

One of the most frequent architecture review questions on Google Cloud is: *'When should we use Agent Platform Pipelines (KFP v2), when should we use TFX, when should we use Cloud Composer (Managed Airflow), and when should we use Cloud Workflows?'* In enterprise systems, these tools are often complementary rather than mutually exclusive.

---

## 🎯 Learning Objectives

By completing **Lesson 04.3: Pipeline Orchestration Trade-Offs — Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows`**, you will be able to:
1. **Compare All Platform Options ("More Than One Way To Do It"):** Analyze the architectural trade-offs, p99 latency SLAs, throughput ceilings, and monthly cost models across all 4 options on **Gemini Enterprise Agent Platform**.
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
    DEC["Architectural Decision:<br/>04.3"] --> OPT1["Option 1:<br/>Agent Platform Pipelines (`KFP v2` SDK)"]
    DEC["Architectural Decision:<br/>04.3"] --> OPT2["Option 2:<br/>TensorFlow Extended (`TFX`) on Agent Platform Pipelines"]
    DEC["Architectural Decision:<br/>04.3"] --> OPT3["Option 3:<br/>Cloud Composer (Managed Apache Airflow)"]
    DEC["Architectural Decision:<br/>04.3"] --> OPT4["Option 4:<br/>Cloud Workflows + Eventarc"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Agent Platform Pipelines (`KFP v2` SDK)** | Serverless Managed ML Orchestrator (`PipelineJob`) | Serverless per-run (0 idle cost) | **\$0.03 per pipeline run** + step compute | Purpose-built for ML: native `Dataset`/`Model`/`Metrics` artifact lineage, content-hash step caching, per-step GPU/TPU specs, `$0` idle cost | Not designed to manage 500 non-ML SaaS connectors (Salesforce, SAP, SFTP) | **Core ML training, HPO, evaluation, and model deployment DAGs** |
| **TensorFlow Extended (`TFX`) on Agent Platform Pipelines** | `tfx.orchestration.experimental.KubeflowV2DagRunner` | Compiles to the same serverless `PipelineJob` engine | \$0.03 per pipeline run + Dataflow/Beam & Trainer compute | Standardized Apache Beam scale-out components (`ExampleGen`, `StatisticsGen`, `SchemaGen`, `Transform` `tft`, `Evaluator` `TFMA`, `Pusher`) | Steeper learning curve; coupled to `tf.train.Example` / TensorFlow ecosystem conventions | Massive-scale TensorFlow/Keras pipelines requiring distributed Apache Beam `tft` preprocessing |
| **Cloud Composer (Managed Apache Airflow)** | `VertexAiCreatePipelineJobOperator` on GKE Airflow | Always-on Airflow Scheduler + Workers | **~\$300–\$800+/mo base environment cost** | Unmatched ecosystem of 1,000+ operators across BigQuery, Dataform, Dataproc Spark, S3, Snowflake, and Slack alerting | No native ML artifact content-hash caching or `ML Metadata` bipartite lineage; expensive if only running a few ML jobs | **Top-level macro orchestrator** that runs upstream ELT (Dataform/Spark) and then triggers an **Agent Platform `PipelineJob`** |
| **Cloud Workflows + Eventarc** | Serverless YAML/JSON HTTP State Machine | Sub-100ms step transition | **\$0.01 per 1,000 internal steps** (\$0 idle) | Ultra-cheap, instant serverless API state machine for triggering REST endpoints, waiting on LROs, and human-approval callbacks | Not a container compute engine (cannot run Python `pandas` or GPU training inside a step) | Lightweight event-driven glue (e.g., GCS file arrival $\rightarrow$ trigger `PipelineJob` $\rightarrow$ notify Slack) |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Best-Practice Enterprise Hybrid Pattern:
# Cloud Composer / Cloud Workflows (Upstream Data ELT) ---> Triggers ---> Agent Platform PipelineJob (KFP v2 ML DAG)
pipeline_job = aiplatform.PipelineJob(
    display_name="enterprise-churn-retraining-kfp",
    template_path="compiled_churn_pipeline.yaml",
    pipeline_root="gs://enterprise-mlops-staging/pipeline_root",
    enable_caching=True,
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
| **Agent Platform Pipelines (`KFP` & `TFX`) Introduction** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) |
| **Build Pipelines with KFP or TFX** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/build-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/build-pipeline) |
| **Run & Monitor Pipeline Jobs** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/run-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/run-pipeline) |
