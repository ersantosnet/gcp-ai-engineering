# 🏛️ Lesson 06.1: Production Model Monitoring — Training-Serving Skew Detection vs. Serving Prediction Drift Detection

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Silent model degradation is the #1 cause of post-deployment ML failure. An upstream microservice might start sending `amount` in cents instead of dollars (**Training-Serving Skew**), or macroeconomic inflation might gradually shift customer spending behavior over 90 days (**Serving Drift**). Agent Platform Model Monitoring captures a configurable sample of online `Endpoint` requests into BigQuery and computes statistical divergence metrics automatically.

---

## 🎯 Learning Objectives

By completing **Lesson 06.1: Production Model Monitoring — Training-Serving Skew Detection vs. Serving Prediction Drift Detection**, you will be able to:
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
    DEC["Architectural Decision:<br/>06.1"] --> OPT1["Option 1:<br/>Training-Serving Skew Detection (`TrainingDataset` Baseline)"]
    DEC["Architectural Decision:<br/>06.1"] --> OPT2["Option 2:<br/>Serving Feature & Prediction Drift Detection (No Baseline Required)"]
    DEC["Architectural Decision:<br/>06.1"] --> OPT3["Option 3:<br/>Custom BigQuery SQL Request/Response Log Auditing"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Training-Serving Skew Detection (`TrainingDataset` Baseline)** | `SkewDetectionConfig` (Jensen-Shannon Divergence for numerical, $L_\infty$ for categorical) | Scheduled window evaluation (e.g. every 1–24 hours) | BigQuery request logging storage + scheduled analysis job | **Compares live serving feature distributions directly against the exact original training dataset (`bq://` or `gs://`)**; immediately catches broken upstream ETL pipelines or unit changes | Requires maintaining read access to the original training baseline table and matching feature column names | **Primary line of defense for all supervised tabular & multimodal models with known training baselines** |
| **Serving Feature & Prediction Drift Detection (No Baseline Required)** | `DriftDetectionConfig` (Sliding window $t$ vs. $t-1$) | Scheduled window evaluation | BigQuery logging + analysis job | **Zero training dataset required**—compares the current serving window against the preceding serving window (`drift_thresholds`) | Very slow, creeping seasonal shifts across consecutive windows can stay just below per-window thresholds unless paired with Skew detection | Third-party/pretrained models where the original training dataset is unavailable, or tracking output probability shift |
| **Custom BigQuery SQL Request/Response Log Auditing** | `bigquery_request_response_logging_config` + Scheduled SQL / Dataform | Near-real-time streaming into BigQuery `<project>.<dataset>.request_response_logging` | BigQuery storage + SQL query bytes | Allows joining live prediction logs with **delayed ground-truth outcomes** (e.g., actual fraud chargebacks 14 days later) to compute true live ROC-AUC & calibration error | Requires custom SQL queries to join prediction `request_id` with downstream business label tables | **Ground-truth delayed label accuracy monitoring** (pairing statistical feature skew with actual business outcome accuracy) |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Configure both Training-Serving Skew (JSD <= 0.15) and Serving Drift (JSD <= 0.20)
monitoring_skew_and_drift_spec = {
    "skew_thresholds": {"transaction_amount": {"value": 0.15}, "merchant_category": {"value": 0.10}},
    "drift_thresholds": {"transaction_amount": {"value": 0.20}, "predicted_fraud_prob": {"value": 0.15}},
    "prediction_sampling_rate": 0.20,
    "monitoring_frequency_hours": 6,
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
| **REST API: modelDeploymentMonitoringJobs Resource** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.modelDeploymentMonitoringJobs](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.modelDeploymentMonitoringJobs) |
| **AgentAnomalies & Monitoring Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-anomalies-overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agent-anomalies-overview) |
| **Troubleshooting Production ML Workloads** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/troubleshooting](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/troubleshooting) |
