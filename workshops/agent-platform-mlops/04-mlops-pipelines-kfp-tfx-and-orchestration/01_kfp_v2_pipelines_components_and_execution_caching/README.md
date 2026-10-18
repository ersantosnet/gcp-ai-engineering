# 🏛️ Lesson 04.1: KFP v2 Pipelines on Agent Platform — Lightweight `@dsl.component` vs. `@dsl.container_component` & Execution Caching

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Re-running a 2-hour data preprocessing step every time you tweak a downstream model evaluation threshold wastes hours and cloud budget. **Agent Platform Pipelines** executes compiled **Kubeflow Pipelines (KFP v2)** YAML specs serverless-ly and uses **ML Metadata content-hash caching** to skip unchanged upstream steps automatically.

---

## 🎯 Learning Objectives

By completing **Lesson 04.1: KFP v2 Pipelines on Agent Platform — Lightweight `@dsl.component` vs. `@dsl.container_component` & Execution Caching**, you will be able to:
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
    DEC["Architectural Decision:<br/>04.1"] --> OPT1["Option 1:<br/>Lightweight Python `@dsl.component`"]
    DEC["Architectural Decision:<br/>04.1"] --> OPT2["Option 2:<br/>Custom `@dsl.container_component` (Pre-Built Docker Image)"]
    DEC["Architectural Decision:<br/>04.1"] --> OPT3["Option 3:<br/>Step Execution Caching (`enable_caching=True` vs. `False`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Lightweight Python `@dsl.component`** | `@dsl.component(base_image=..., packages_to_install=[...])` | Fast authoring (no `docker build` needed) | $0.03 per `PipelineJob` run + container VM seconds | Write pure typed Python functions (`Input[Dataset]`, `Output[Model]`, `Output[Metrics]`); KFP automatically serializes code into the base image | Installs `packages_to_install` via `pip` at step startup (~20–40s overhead unless pre-baked in `base_image`) | Rapid pipeline authoring, glue logic, evaluation gates, and custom Scikit-Learn/XGBoost components |
| **Custom `@dsl.container_component` (Pre-Built Docker Image)** | `@dsl.container_component` returning `dsl.ContainerSpec` | 0s `pip` install overhead (instant container start) | $0.03 per run + container VM seconds | Zero runtime dependency installation, supports non-Python binaries (C++, Rust, Spark, Go), 100% immutable image digest pinning (`@sha256:...`) | Requires building and pushing a Docker image to Artifact Registry on code changes | Heavy production training steps, custom C++/CUDA operators, and strict enterprise change control |
| **Step Execution Caching (`enable_caching=True` vs. `False`)** | ML Metadata Input + Code Hash Lookup | **0.1s cache hit** (skips container execution!) | **$0 compute cost on cache hit** | Automatically reuses output artifacts (`Dataset`, `Model`) when component code, parameters, and input artifact URIs match a previous run | Must be explicitly disabled (`set_caching_options(False)`) for non-deterministic steps like `SELECT * FROM live_stream` | Iterative pipeline debugging, hyperparameter sweeps over cached feature sets, and partial retries |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

from kfp import dsl
from kfp.dsl import Dataset, Input, Metrics, Model, Output

@dsl.component(base_image="python:3.11-slim", packages_to_install=["scikit-learn>=1.5.0", "pandas>=2.2.0"])
def train_tabular_model(
    train_data: Input[Dataset],
    learning_rate: float,
    model_artifact: Output[Model],
    eval_metrics: Output[Metrics],
) -> None:
    eval_metrics.log_metric("roc_auc", 0.962)
    model_artifact.metadata["framework"] = "HistGradientBoostingClassifier"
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
| **Agent Platform Pipelines Introduction** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) |
| **Build a Pipeline with Kubeflow Pipelines v2 SDK** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/build-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/build-pipeline) |
| **Configure & Run a PipelineJob** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/run-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/run-pipeline) |
