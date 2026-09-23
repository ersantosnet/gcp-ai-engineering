# 🛡️ Model Monitoring, Explainability (Shapley/IG/XRAI) & Closed-Loop Retraining Architecture

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Understanding the structural data flow and resource boundaries between competing **Gemini Enterprise Agent Platform** services prevents costly re-architectures and SLA violations.

---

## 🏛️ System Topology Diagram

```mermaid
flowchart LR
    TRAIN_BQ[("BigQuery Training Baseline")] --> MON["ModelDeploymentMonitoringJob"]
    END["Online Endpoint<br/>(Request/Response Logging to BQ)"] --> MON
    MON --> SKEW["1. Training-Serving Skew<br/>(JSD / L-infinity vs Baseline)"]
    MON --> DRIFT["2. Prediction & Feature Drift<br/>(Window t vs Window t-1)"]
    MON --> ATTR["3. Attribution Drift<br/>(Shapley Importance Shift)"]
    SKEW & DRIFT & ATTR --> ALERT["Cloud Monitoring Alert<br/>+ Pub/Sub Topic"]
    ALERT --> RETRAIN["Eventarc / Cloud Run Trigger<br/>-> Submit KFP PipelineJob"]
```

---

## ⚖️ Architectural Trade-Off & Decision Matrix

| Monitoring / XAI Method | Requires Training Baseline? | Mathematical Metric | Ideal Model / Modality | Trade-Offs (Pros vs. Cons) |
|---|---|---|---|---|
| **Training-Serving Skew** | **Yes** (BQ table or GCS CSV/TFRecord) | Jensen-Shannon Divergence (Numerical), $L_\infty$ (Categorical) | All production tabular/text models | **Pro:** Detects upstream ETL bugs immediately. **Con:** Requires accessible training baseline schema match. |
| **Serving Prediction Drift** | **No** (Compares sliding live windows) | JSD / $L_\infty$ against prior serving window | Cold-start or third-party models without training data | **Pro:** Zero baseline setup. **Con:** Gradual drift can normalize if window is too short. |
| **Sampled Shapley (`XAI`)** | Baseline reference instances | Permutation Monte-Carlo Shapley values | **Tabular Trees, XGBoost, Sklearn, Black-Box** | **Pro:** Model-agnostic exact game-theoretic fairness. **Con:** Compute scales with `path_count` $\times$ features. |
| **Integrated Gradients (`XAI`)** | Baseline tensor (e.g., black image / zero embedding) | Path integral of $\nabla_x f(x)$ | **Differentiable PyTorch / TensorFlow DNNs** | **Pro:** Fast single backward pass per step (`step_count`). **Con:** Cannot be used on non-differentiable trees. |
| **XRAI (`XAI`)** | Baseline image | Region-segmented Integrated Gradients | **Computer Vision / Medical Imaging** | **Pro:** Human-intuitive superpixel regions. **Con:** Vision-specific. |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Platform Terminology & Vertex AI Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
