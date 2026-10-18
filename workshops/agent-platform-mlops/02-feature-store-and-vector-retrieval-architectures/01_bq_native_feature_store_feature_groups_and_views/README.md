# 🏛️ Lesson 02.1: BigQuery-Native Feature Store — `FeatureGroup`, `FeatureView` & Point-in-Time Correctness

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Traditional feature stores required duplicating data from your analytical warehouse into a proprietary offline store—doubling storage costs and creating synchronization bugs. Agent Platform's BigQuery-native Feature Store registers existing BigQuery tables or views directly as `FeatureGroup`s with zero data duplication and guarantees point-in-time historical joins.

---

## 🎯 Learning Objectives

By completing **Lesson 02.1: BigQuery-Native Feature Store — `FeatureGroup`, `FeatureView` & Point-in-Time Correctness**, you will be able to:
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
    DEC["Architectural Decision:<br/>02.1"] --> OPT1["Option 1:<br/>BigQuery-Native `FeatureGroup` + `FeatureView` (Registry Mode)"]
    DEC["Architectural Decision:<br/>02.1"] --> OPT2["Option 2:<br/>Dataform / dbt Materialized Point-in-Time SQL Views"]
    DEC["Architectural Decision:<br/>02.1"] --> OPT3["Option 3:<br/>Legacy Offline `Featurestore` (`batch_serve_to_bq`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BigQuery-Native `FeatureGroup` + `FeatureView` (Registry Mode)** | `FeatureGroup` wrapping BQ Table/View | Zero-copy offline, cron/continuous sync to online | $0 extra offline storage (uses existing BigQuery table) | Single source of truth in BigQuery, built-in point-in-time historical training join (`feature_timestamp`), selective `FeatureView` materialization | Requires `entity_id` and `feature_timestamp` columns on the underlying BigQuery table/view | All modern tabular & hybrid MLOps architectures on Google Cloud |
| **Dataform / dbt Materialized Point-in-Time SQL Views** | `AS OF SYSTEM TIME` / Windowed SQL Joins | Batch SQL execution (~seconds/minutes) | BigQuery query compute only | 100% SQL control over complex multi-window temporal aggregations (`7d`, `30d`, `90d`) | Does not automatically provision a sub-10ms online key-value store without pairing with `FeatureOnlineStore` | Complex upstream feature transformations feeding into a `FeatureGroup` |
| **Legacy Offline `Featurestore` (`batch_serve_to_bq`)** | Deprecated v1 `EntityType` offline store | Minutes to hours export lag | Duplicate managed storage charge | Supported legacy v1 SDK calls | Duplicates data outside BigQuery, higher cost, slower sync | Legacy maintenance only—migrate to BigQuery-native `FeatureGroup` |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Register a BigQuery table directly as a zero-copy FeatureGroup
feature_group = {
    "name": "projects/enterprise-mlops-prod/locations/us-central1/featureGroups/customer_risk_signals",
    "big_query": {
        "big_query_source": {"input_uri": "bq://enterprise-mlops-prod.ml_curated.customer_risk_features"},
        "entity_id_columns": ["customer_id"],
    },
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
| **REST API: featureGroups Resource** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureGroups](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureGroups) |
| **REST API: featureOnlineStores.featureViews** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores.featureViews](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores.featureViews) |
| **RAG Engine & Feature Store Integration** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview) |
