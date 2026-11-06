# 🏛️ Lesson 03.4: Experiment Tracking & Lineage Compared — Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

When a production model exhibits drift 6 months after deployment, compliance auditors and ML engineers must trace the exact training dataset snapshot, feature view version, hyperparameters, and git commit that produced the model artifact. Agent Platform provides three complementary tracking layers: **Experiments (`start_run`)**, **ML Metadata (`MetadataStore`)**, and **Managed TensorBoard**.

---

## 🎯 Learning Objectives

By completing **Lesson 03.4: Experiment Tracking & Lineage Compared — Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard**, you will be able to:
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
    DEC["Architectural Decision:<br/>03.4"] --> OPT1["Option 1:<br/>Agent Platform Experiments (`aiplatform.init(experiment=...)`)"]
    DEC["Architectural Decision:<br/>03.4"] --> OPT2["Option 2:<br/>Agent Platform ML Metadata (`MetadataStore`)"]
    DEC["Architectural Decision:<br/>03.4"] --> OPT3["Option 3:<br/>Managed TensorBoard (`Tensorboard` / `TensorboardExperiment`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Agent Platform Experiments (`aiplatform.init(experiment=...)`)** | `start_run()`, `log_params()`, `log_metrics()`, `get_experiment_df()` | Real-time scalar/param logging | \$0 (Backed by `MetadataStore`) | Clean MLflow-style Python API (`log_params`, `log_metrics`, `log_classification_metrics`), instant `pd.DataFrame` comparison across runs | Focused on flat run comparison rather than deep multi-hop DAG execution graphs | Interactive hyperparameter experiment comparisons in notebooks and `CustomJob` scripts |
| **Agent Platform ML Metadata (`MetadataStore`)** | `Artifact`, `Execution`, `Context` Lineage Graph | Transactional graph writes | \$0 metadata storage | Captures the **complete bipartite lineage DAG** (`Dataset` $\rightarrow$ `PreprocessExecution` $\rightarrow$ `TransformedData` $\rightarrow$ `TrainExecution` $\rightarrow$ `Model`); powers KFP step caching | Low-level graph schema if queried directly without KFP or Experiments SDK | Automated end-to-end compliance auditing, artifact provenance, and KFP cache resolution |
| **Managed TensorBoard (`Tensorboard` / `TensorboardExperiment`)** | `aiplatform.upload_tb_logs()` / Continuous Profiler | Streaming tfevents upload | Per-active-user or storage-backed | Rich high-frequency step curves (loss/gradients per batch), embedding projector, and **PyTorch/TF GPU kernel profiling** | Overkill for simple 10-row tabular Scikit-Learn summary metrics | Deep learning training diagnostics, gradient explosion debugging, and GPU utilization profiling |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Log parameters, classification metrics, and lineage to Agent Platform Experiments
aiplatform.init(project="enterprise-mlops-prod", location="us-central1", experiment="fraud-champion-tracking")
with aiplatform.start_run("run-histgbdt-v4") as run:
    run.log_params({"learning_rate": 0.05, "max_leaf_nodes": 63, "l2_regularization": 1.0})
    run.log_metrics({"roc_auc": 0.964, "pr_auc": 0.842, "brier_score": 0.031})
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
| **REST API: metadataStores Artifact & Execution Lineage** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.metadataStores](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.metadataStores) |
| **REST API: tensorboards & Experiments** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.tensorboards](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.tensorboards) |
| **Agent Platform Pipelines Lineage & Metadata** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) |
