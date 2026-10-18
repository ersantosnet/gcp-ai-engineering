# 🏛️ Lesson 01.4: Managed Datasets (`TabularDataset`) vs. Direct BigQuery/GCS & Enterprise Security Controls (VPC-SC, PSC, CMEK)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

In regulated healthcare, finance, and government environments, training data cannot traverse public internet routes and encryption keys must be customer-controlled. Choosing between Managed Datasets versus direct BigQuery/GCS reads—and pairing them with VPC Service Controls (VPC-SC), Private Service Connect (PSC), and CMEK—forms the security foundation of enterprise MLOps.

---

## 🎯 Learning Objectives

By completing **Lesson 01.4: Managed Datasets (`TabularDataset`) vs. Direct BigQuery/GCS & Enterprise Security Controls (VPC-SC, PSC, CMEK)**, you will be able to:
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
    DEC["Architectural Decision:<br/>01.4"] --> OPT1["Option 1:<br/>Agent Platform Managed Dataset (`TabularDataset` / `ImageDataset`)"]
    DEC["Architectural Decision:<br/>01.4"] --> OPT2["Option 2:<br/>Direct BigQuery Storage Read API (`BigQueryReadClient`)"]
    DEC["Architectural Decision:<br/>01.4"] --> OPT3["Option 3:<br/>Direct Cloud Storage Sharded Parquet / TFRecord"]
    DEC["Architectural Decision:<br/>01.4"] --> OPT4["Option 4:<br/>Security Perimeter: VPC-SC + Private Service Connect (PSC) + CMEK"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Agent Platform Managed Dataset (`TabularDataset` / `ImageDataset`)** | `aiplatform.TabularDataset.create(bq_source=...)` | Metadata pointer (0-copy over BQ/GCS) | $0 metadata wrapper | Integrates natively with AutoML, tracks dataset lineage in `ML Metadata`, supports managed train/val/test splits | Adds an extra API resource wrapper when using custom PyTorch/Sklearn scripts | AutoML workflows, managed data labeling, and strict KFP dataset artifact lineage |
| **Direct BigQuery Storage Read API (`BigQueryReadClient`)** | High-throughput Arrow/Avro gRPC streams | Up to GB/s parallel stream throughput | BigQuery Storage Read API bytes scanned | Zero intermediate GCS staging, SQL pushdown filtering, direct `pandas`/`polars`/`ray` ingestion | Requires custom IAM & Storage Read API session handling in custom containers | Large-scale tabular custom training in Scikit-Learn, XGBoost, LightGBM & Ray |
| **Direct Cloud Storage Sharded Parquet / TFRecord** | `gs://` URI shards | Multi-GB/s sequential read | $0.02/GB/mo GCS standard storage | Ideal for unstructured images, audio, and massive multi-epoch PyTorch `IterableDataset` streaming | Point-in-time SQL joins must be materialized prior to GCS export | Deep learning (PyTorch/JAX/TF) multi-epoch training over millions of media/tensor shards |
| **Security Perimeter: VPC-SC + Private Service Connect (PSC) + CMEK** | Network & KMS Perimeter | 0ms encryption overhead | KMS key version cost + PSC forwarding rule | Prevents data exfiltration (`VPC-SC`), eliminates public IPs (`PSC`), and enforces cryptographic revocation (`CMEK`) | Requires network/IAM pre-provisioning before job submission | Mandatory for HIPAA, PCI-DSS, FedRAMP, and tier-1 enterprise production |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

dataset = aiplatform.TabularDataset.create(
    display_name="enterprise-fraud-transactions-v1",
    bq_source="bq://enterprise-mlops-prod.ml_curated.fraud_features_pit",
    encryption_spec_key_name="projects/enterprise-mlops-prod/locations/us-central1/keyRings/mlops-kr/cryptoKeys/mlops-cmek",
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
| **Machine Learning Security Controls** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/security-controls](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/security-controls) |
| **Shared Responsibility Model in ML** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/shared-responsibility](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/shared-responsibility) |
| **Quotas & System Limits** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/quotas](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/quotas) |
