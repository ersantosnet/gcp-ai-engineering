# 🏛️ Lesson 03.1: Custom Training Paradigms — Pre-Built Containers vs. Custom Docker Containers vs. AutoML vs. BQML

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Every training workload sits on a spectrum between development velocity and systems control. Agent Platform supports 5 distinct ways to train a model—knowing when to use Pre-Built Training Containers versus Custom Docker Containers (`WorkerPoolSpec`), AutoML, or BigQuery ML prevents unnecessary Dockerfile maintenance while unlocking multi-node GPU/TPU gang scheduling when needed.

---

## 🎯 Learning Objectives

By completing **Lesson 03.1: Custom Training Paradigms — Pre-Built Containers vs. Custom Docker Containers vs. AutoML vs. BQML**, you will be able to:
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
    DEC["Architectural Decision:<br/>03.1"] --> OPT1["Option 1:<br/>Serverless `CustomTrainingJob` (Pre-Built Container)"]
    DEC["Architectural Decision:<br/>03.1"] --> OPT2["Option 2:<br/>Serverless `CustomContainerTrainingJob` (Custom Docker Image)"]
    DEC["Architectural Decision:<br/>03.1"] --> OPT3["Option 3:<br/>AutoML (`AutoMLTabularTrainingJob` / Vision / Forecasting)"]
    DEC["Architectural Decision:<br/>03.1"] --> OPT4["Option 4:<br/>BigQuery ML (`CREATE MODEL`) + Model Registry Export"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Serverless `CustomTrainingJob` (Pre-Built Container)** | `aiplatform.CustomTrainingJob(script_path=..., container_uri=...)` | 2–4 min cold start | Per-second GCE/GPU training VM rate ($0 idle) | Zero Dockerfile authoring—Google maintains optimized PyTorch, TensorFlow, Scikit-Learn, and XGBoost images with CUDA pre-configured | Custom OS/apt packages require runtime `requirements` installation on startup | 80% of standard Scikit-Learn, XGBoost, PyTorch, and TensorFlow training jobs |
| **Serverless `CustomContainerTrainingJob` (Custom Docker Image)** | `aiplatform.CustomContainerTrainingJob(container_uri=...)` | 1–3 min (pre-baked dependencies) | Per-second VM rate + Artifact Registry storage | 100% deterministic dependencies, compiled C++/Rust extensions, zero startup `pip install` latency, multi-node `WorkerPoolSpec` | Requires CI/CD Cloud Build pipeline to build and push images to Artifact Registry | Multi-GPU/TPU distributed training (`torchrun`/DeepSpeed) and strict air-gapped VPC-SC environments |
| **AutoML (`AutoMLTabularTrainingJob` / Vision / Forecasting)** | `aiplatform.AutoMLTabularTrainingJob` | 1–8 hours neural architecture search | Per-node-hour AutoML training rate | Automatically searches ensembles of neural nets & gradient boosted trees, handles missing values/text/timestamps automatically | Higher training cost than a single XGBoost fit; black-box internal ensemble architecture | Rapid high-accuracy baselines and complex multimodal tabular datasets |
| **BigQuery ML (`CREATE MODEL`) + Model Registry Export** | `CREATE OR REPLACE MODEL ... OPTIONS(model_registry='vertex_ai')` | Seconds to minutes in-warehouse | BigQuery SQL slots / bytes processed | Zero data movement out of BigQuery, automatic registration into Agent Platform Model Registry for online endpoint serving | Limited to SQL-supported architectures (XGBoost, DNN, Wide & Deep, ARIMA_PLUS, Matrix Factorization) | Tabular datasets already living in BigQuery where SQL engineering velocity is paramount |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

custom_job = aiplatform.CustomTrainingJob(
    display_name="fraud-xgboost-distributed-v1",
    script_path="train.py",
    container_uri="us-docker.pkg.dev/vertex-ai/training/xgboost-cpu.2-1:latest",
    requirements=["scikit-learn>=1.5.0", "optuna>=3.6.0"],
    model_serving_container_image_uri="us-docker.pkg.dev/vertex-ai/prediction/xgboost-cpu.2-1:latest",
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
| **Supported ML Frameworks & Pre-Built Containers** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/supported-frameworks](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/supported-frameworks) |
| **REST API: customJobs Resource & WorkerPoolSpec** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.customJobs](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.customJobs) |
| **Machine Learning Python SDK Reference** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref) |
