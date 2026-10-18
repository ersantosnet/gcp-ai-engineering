# 🏛️ Lesson 05.4: Inference Protocols & Modes — Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob`

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Real-world inference rarely passes clean float arrays directly into `model.predict()`. Often you must enrich requests with custom Python preprocessing, apply calibrated business post-processing, send binary protobuf/image payloads (`raw_predict`), or score 50 million rows overnight in BigQuery (`BatchPredictionJob`).

---

## 🎯 Learning Objectives

By completing **Lesson 05.4: Inference Protocols & Modes — Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob`**, you will be able to:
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
    DEC["Architectural Decision:<br/>05.4"] --> OPT1["Option 1:<br/>Custom Prediction Routine (`CPR` — `Predictor` Subclass)"]
    DEC["Architectural Decision:<br/>05.4"] --> OPT2["Option 2:<br/>Standard `predict` vs. `raw_predict` vs. `streamRawPredict` (gRPC)"]
    DEC["Architectural Decision:<br/>05.4"] --> OPT3["Option 3:<br/>Asynchronous `BatchPredictionJob` (BigQuery / GCS Native)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Custom Prediction Routine (`CPR` — `Predictor` Subclass)** | `google.cloud.aiplatform.prediction.Predictor` (`load`, `preprocess`, `predict`, `postprocess`) | `~0.5ms` in-process Python overhead | $0 extra cost (runs inside the endpoint container) | Bundles custom `preprocess()` (e.g., feature lookups, tokenization) and `postprocess()` (threshold calibration, label mapping) without writing a FastAPI/Flask web server from scratch; supports local `LocalModel` Docker testing | Python single-process GIL bounds if `preprocess` does heavy CPU work | Adding custom Python pre/post-processing around Scikit-Learn, XGBoost, or PyTorch models |
| **Standard `predict` vs. `raw_predict` vs. `streamRawPredict` (gRPC)** | `Endpoint.predict()` vs. `Endpoint.raw_predict()` | `raw_predict` / gRPC saves ~2–5ms JSON parsing overhead | Same Endpoint replica cost | `predict` enforces standard `{instances: [], predictions: []}` JSON schema (required for automatic Model Monitoring); `raw_predict` accepts arbitrary HTTP headers/binary bodies; `streamRawPredict` enables bidirectional gRPC streaming | `raw_predict` bypasses standard `instances` JSON schema unless logged explicitly | Use `predict` for standard tabular/monitored APIs; use `raw_predict` / `streamRawPredict` for binary images, custom protobufs, or streaming token outputs |
| **Asynchronous `BatchPredictionJob` (BigQuery / GCS Native)** | `model.batch_predict(bigquery_source=..., bigquery_destination_prefix=...)` | Minutes to hours (processes 10M–1B+ rows) | **Ephemeral batch VMs (tears down to $0 immediately after job finishes!)** | Highest throughput per dollar for bulk scoring, reads directly from BigQuery tables and writes predictions back to a BigQuery destination table with zero always-on endpoint cost | Asynchronous job latency (2–5 min startup)—cannot serve interactive `<50ms` user clicks | Nightly customer churn scoring, campaign propensity ranking, and catalog-wide batch inference |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Asynchronous BatchPredictionJob reading & writing directly to BigQuery
batch_job = registered_model.batch_predict(
    job_display_name="nightly-50m-customer-ltv-batch-score",
    bigquery_source="bq://enterprise-mlops-prod.ml_curated.active_customers_daily",
    bigquery_destination_prefix="bq://enterprise-mlops-prod.ml_predictions",
    machine_type="n1-standard-8",
    starting_replica_count=4,
    max_replica_count=16,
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
| **REST API: batchPredictionJobs Resource** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.batchPredictionJobs](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.batchPredictionJobs) |
| **REST API: endpoints.rawPredict & streamRawPredict** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/rawPredict](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/rawPredict) |
| **REST API: endpoints.predict** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/predict](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/predict) |
