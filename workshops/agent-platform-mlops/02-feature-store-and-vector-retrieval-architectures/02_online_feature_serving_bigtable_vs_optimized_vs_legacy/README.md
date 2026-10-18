# 🏛️ Lesson 02.2: Online Feature Serving Trade-Offs — `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`) vs. Legacy vs. In-Container CPR

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

When an online fraud or recommendation endpoint receives a request, it has less than 15 milliseconds total budget to fetch features and run inference. Agent Platform provides two distinct storage engines inside `FeatureOnlineStore` (**Optimized Serving** and **Bigtable Serving**), plus the option of stateless **In-Container Custom Prediction Routines (`CPR`)**.

---

## 🎯 Learning Objectives

By completing **Lesson 02.2: Online Feature Serving Trade-Offs — `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`) vs. Legacy vs. In-Container CPR**, you will be able to:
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
    DEC["Architectural Decision:<br/>02.2"] --> OPT1["Option 1:<br/>`FeatureOnlineStore` — Optimized Serving (`DedicatedServingEndpoint`)"]
    DEC["Architectural Decision:<br/>02.2"] --> OPT2["Option 2:<br/>`FeatureOnlineStore` — Bigtable Serving (`bigtable` spec)"]
    DEC["Architectural Decision:<br/>02.2"] --> OPT3["Option 3:<br/>Legacy `Featurestore` (`EntityType` Online Serving)"]
    DEC["Architectural Decision:<br/>02.2"] --> OPT4["Option 4:<br/>In-Container Transformation (`CustomPredictionRoutine` / Sklearn `Pipeline`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`FeatureOnlineStore` — **Optimized Serving** (`DedicatedServingEndpoint`)** | In-Memory Optimized Columnar/Vector Engine | **< 2.0 ms p99** | Compute nodes + private endpoint hourly rate | Sub-2ms tail latency, supports **built-in Vector/Embedding KNN similarity lookup** alongside scalar features, zero-copy sync from BigQuery | Index optimization takes slightly longer during large batch syncs than raw Bigtable writes | Low-latency real-time recommendation, fraud scoring, and hybrid scalar+embedding lookups |
| **`FeatureOnlineStore` — **Bigtable Serving** (`bigtable` spec)** | Managed Cloud Bigtable Cluster Backend | **5.0 – 10.0 ms p99** | Per Bigtable node/hour ($0.65/node/hr) + storage | Massive horizontal write ingestion throughput (100k+ writes/sec), instantaneous row updates, predictable Bigtable autoscaling | Higher p99 read tail latency than Optimized Serving; does not support native vector KNN search | High-velocity streaming telemetry features with frequent row overwrites |
| **Legacy `Featurestore` (`EntityType` Online Serving)** | Legacy v1 Bigtable wrapper | 6.0 – 12.0 ms p99 | Legacy node pricing + duplicate offline storage | Backward compatibility with v1 pipelines | Requires dual-write ingestion outside BigQuery; no `FeatureView` decoupling | Legacy v1 workloads prior to migration |
| **In-Container Transformation (`CustomPredictionRoutine` / Sklearn `Pipeline`)** | Stateless Python/C++ inside Serving Container | **< 0.5 ms (in-process)** | **$0 extra feature store cost** | Zero network hop, impossible to have training-serving formula mismatch when bundled in `Pipeline` | Cannot look up stateful historical aggregations (e.g., `customer_90d_chargeback_count`) not passed in the request JSON | Stateless request-time features (`log(amount)`, `hour_of_day`, `OneHotEncoder`, text tokenization) |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Compare Optimized (<2ms + Embeddings) vs Bigtable (~6ms) FeatureOnlineStore specs
optimized_online_store_spec = {
    "optimized": {},
    "dedicated_serving_endpoint": {"enable_private_service_connect": False},
}
bigtable_online_store_spec = {
    "bigtable": {
        "auto_scaling": {"min_node_count": 1, "max_node_count": 10, "cpu_utilization_target": 50}
    }
}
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
| **REST API: featureOnlineStores Resource (Bigtable vs Optimized)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores) |
| **REST API: FetchFeatureValues Online Lookup** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores.featureViews/fetchFeatureValues](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores.featureViews/fetchFeatureValues) |
| **REST API: SearchNearestEntities in FeatureView** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores.featureViews/searchNearestEntities](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores.featureViews/searchNearestEntities) |
