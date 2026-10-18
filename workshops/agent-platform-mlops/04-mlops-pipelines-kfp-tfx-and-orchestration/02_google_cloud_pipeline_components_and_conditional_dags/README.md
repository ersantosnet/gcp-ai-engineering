# 🏛️ Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Writing custom Python wrappers just to trigger a BigQuery query, upload a model to Model Registry, run `BatchPredictionJob`, or evaluate a challenger against the current production champion introduces unnecessary maintenance bugs. Google maintains **`google-cloud-pipeline-components` (`GCPC`)**—production-hardened components with built-in IAM, retry logic, and `ML Metadata` integration.

---

## 🎯 Learning Objectives

By completing **Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`)**, you will be able to:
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
    DEC["Architectural Decision:<br/>04.2"] --> OPT1["Option 1:<br/>Official `google_cloud_pipeline_components` (`GCPC` v1/v2)"]
    DEC["Architectural Decision:<br/>04.2"] --> OPT2["Option 2:<br/>Custom `@dsl.component` Python Step"]
    DEC["Architectural Decision:<br/>04.2"] --> OPT3["Option 3:<br/>Conditional Quality Gates (`dsl.If` / `dsl.OneOf` / `dsl.ParallelFor`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Official `google_cloud_pipeline_components` (`GCPC` v1/v2)** | `BigqueryQueryJobOp`, `ModelUploadOp`, `EndpointDeployOp`, `ModelEvaluationClassificationOp` | Serverless API delegation (minimal launcher VM) | Billed primarily for target GCP service (BQ / Endpoint / CustomJob) | Zero custom SDK glue code, officially maintained by Google Cloud, automatic `gcp_resources` metadata tracking and console UI deep-links | Fixed input/output schema defined by the official component specification | BigQuery ELT steps, Model Registry uploads, Endpoint traffic splitting, and Model Evaluation slices |
| **Custom `@dsl.component` Python Step** | User-authored Python function | Runs inside dedicated KFP worker pod | Worker pod vCPU/RAM duration | Complete flexibility for domain-specific business metrics (e.g., expected dollar profit matrix, fairness demographic parity checks) | You own unit testing, retry handling, and SDK version upgrades | Custom domain feature engineering, proprietary model architectures, and custom profit-threshold gates |
| **Conditional Quality Gates (`dsl.If` / `dsl.OneOf` / `dsl.ParallelFor`)** | KFP Control Flow DAG Operators | 0ms DAG evaluation | $0 control flow overhead | Prevents bad models from ever reaching production (`with dsl.If(eval_task.outputs['auc'] > champion_auc): deploy()`) | Deeply nested conditionals should be kept clean for DAG readability | Automated Champion vs. Challenger promotion gates and multi-region parallel model training (`ParallelFor`) |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

@dsl.pipeline(name="champion-challenger-promotion-pipeline")
def fraud_mlops_pipeline(project: str, region: str, min_roc_auc_threshold: float = 0.94) -> None:
    # Step 1: Train -> Step 2: Evaluate -> Step 3: Conditional Gate (dsl.If)
    pass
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
| **Agent Platform Pipelines Overview & GCPC** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) |
| **Build Conditional & Modular Pipelines** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/build-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/build-pipeline) |
| **Visualize & Compare Pipeline Runs** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/visualize-compare-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/visualize-compare-pipeline) |
