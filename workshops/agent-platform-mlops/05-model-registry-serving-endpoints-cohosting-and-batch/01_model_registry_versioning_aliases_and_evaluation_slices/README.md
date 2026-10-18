# 🏛️ Lesson 05.1: Agent Platform Model Registry — Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Storing raw `.joblib` or `.pt` files in loose Cloud Storage folders makes it impossible to track which model version is currently serving in production or roll back safely. **Agent Platform Model Registry** provides immutable numeric versions (`v1`, `v2`, `v3`), mutable semantic **Version Aliases** (`champion`, `challenger`, `canary`), and attached **Model Evaluations**.

---

## 🎯 Learning Objectives

By completing **Lesson 05.1: Agent Platform Model Registry — Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices**, you will be able to:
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
    DEC["Architectural Decision:<br/>05.1"] --> OPT1["Option 1:<br/>Agent Platform Model Registry (`Model.upload` with `parent_model`)"]
    DEC["Architectural Decision:<br/>05.1"] --> OPT2["Option 2:<br/>BigQuery ML Registered Models (`OPTIONS(model_registry='vertex_ai')`)"]
    DEC["Architectural Decision:<br/>05.1"] --> OPT3["Option 3:<br/>Raw GCS Artifact Folders (`gs://bucket/models/v1/model.joblib`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Agent Platform Model Registry (`Model.upload` with `parent_model`)** | `aiplatform.Model.upload(parent_model=..., version_aliases=['challenger'])` | Instant alias pointer swap | **$0 Registry metadata fee** (pay only for GCS artifact bytes) | Central governance across Custom Jobs, AutoML, and **BigQuery ML models**, mutable `version_aliases` (`champion`/`challenger`), direct 1-click deployment to Endpoints or Batch jobs | Model weights still reside in an underlying GCS `artifact_uri` | **Universal system of record for all production models on Google Cloud** |
| **BigQuery ML Registered Models (`OPTIONS(model_registry='vertex_ai')`)** | In-Warehouse SQL $\rightarrow$ Model Registry Sync | Automatic on `CREATE MODEL` completion | $0 Registry fee | Allows SQL-trained BQML models to be deployed directly to real-time `<10ms` Agent Platform Online Endpoints alongside Python models | Requires specifying `vertex_ai_model_id` in BQML `OPTIONS` | Unifying SQL-trained BQML models and Python-trained custom models in one enterprise registry |
| **Raw GCS Artifact Folders (`gs://bucket/models/v1/model.joblib`)** | Unregistered Object Storage | Direct GCS download | $0.02/GB/mo | Simple file storage | Zero version aliasing, no evaluation slice attachment, no audit trail of which endpoint serves which artifact | Internal staging only—always register into Model Registry via `Model.upload()` |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

registered_model = aiplatform.Model.upload(
    display_name="enterprise-churn-classifier",
    artifact_uri="gs://enterprise-mlops-staging/models/churn_v2/",
    serving_container_image_uri="us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest",
    parent_model="projects/enterprise-mlops-prod/locations/us-central1/models/482910384",
    is_default_version=False,
    version_aliases=["challenger", "rc-2026-09"],
    version_description="HistGradientBoostingClassifier with calibrated threshold 0.38",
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
| **REST API: models Resource & Version Aliases** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.models](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.models) |
| **REST API: models.evaluations & Slice Metrics** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.models.evaluations](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.models.evaluations) |
| **Machine Learning Python SDK Reference** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref) |
