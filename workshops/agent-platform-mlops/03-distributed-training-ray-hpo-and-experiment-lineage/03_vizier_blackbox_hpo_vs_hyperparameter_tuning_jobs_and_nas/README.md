# 🏛️ Lesson 03.3: Hyperparameter & Architecture Optimization — Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Tuning hyperparameters or neural network topologies via brute-force grid search wastes thousands of GPU hours. Agent Platform offers three distinct optimization engines: **Agent Platform Vizier** (decoupled Bayesian Ask-and-Tell API with Multi-Objective Pareto frontiers), **Managed `HyperparameterTuningJob`** (coupled container trial runner), and **Neural Architecture Search (`NasJob` + `PyGlove`)**.

---

## 🎯 Learning Objectives

By completing **Lesson 03.3: Hyperparameter & Architecture Optimization — Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`)**, you will be able to:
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
    DEC["Architectural Decision:<br/>03.3"] --> OPT1["Option 1:<br/>Agent Platform Vizier (`StudySpec` Ask-and-Tell API)"]
    DEC["Architectural Decision:<br/>03.3"] --> OPT2["Option 2:<br/>Managed `HyperparameterTuningJob`"]
    DEC["Architectural Decision:<br/>03.3"] --> OPT3["Option 3:<br/>Neural Architecture Search (`NasJob` + `PyGlove`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Agent Platform Vizier (`StudySpec` Ask-and-Tell API)** | `VizierServiceClient` (`SuggestTrials` / `CompleteTrial`) | Milliseconds per Bayesian suggestion | Free tier for standard studies / per-trial fee for advanced algorithms | **Decoupled from compute** (tune models running on Ray, BigQuery, local Cloudtop, or GKE!), supports **Multi-Objective Pareto Optimization** (e.g., maximize AUC AND minimize latency) | User code orchestrates the trial evaluation loop (`SuggestTrials` -> evaluate -> `AddTrialMeasurement`) | Multi-objective optimization, tuning non-CustomJob targets (Ray, BQML, prompt/RAG weights, pricing rules) |
| **Managed `HyperparameterTuningJob`** | `aiplatform.HyperparameterTuningJob` | Spins up `max_parallel_trial_count` `CustomJob` containers | Pay only for the underlying `CustomJob` trial VMs | Fully managed container orchestration, automatic early stopping (`MedianAutomatedStoppingSpec` / `DecayCurveAutomatedStoppingSpec`), zero ask-and-tell boilerplate | Tied strictly to `CustomJob` training containers (each trial boots a container unless paired with `PersistentResource`) | Standard parallel hyperparameter tuning of containerized PyTorch/XGBoost/Sklearn training scripts |
| **Neural Architecture Search (`NasJob` + `PyGlove`)** | `aiplatform.NasJob` + `pyglove` symbolic search spaces | Multi-trial reinforcement/evolutionary controller | Trial compute + NAS controller | Symbolically mutates Python model architectures (`pg.oneof`, layer depths, kernel sizes, attention heads) under hardware latency constraints | Higher compute budget required to explore large architectural search spaces | Designing custom hardware-aware Vision, Audio, or Edge neural network backbones |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Multi-Objective Vizier StudySpec: Maximize ROC-AUC while Minimizing Inference Latency (ms)
vizier_study_spec = {
    "metrics": [
        {"metric_id": "roc_auc", "goal": "MAXIMIZE"},
        {"metric_id": "p99_latency_ms", "goal": "MINIMIZE", "safety_config": {"safety_threshold": 10.0}},
    ],
    "parameters": [
        {"parameter_id": "learning_rate", "double_value_spec": {"min_value": 1e-4, "max_value": 0.3}, "scale_type": "UNIT_LOG_SCALE"},
        {"parameter_id": "max_depth", "integer_value_spec": {"min_value": 3, "max_value": 12}},
    ],
    "algorithm": "ALGORITHM_UNSPECIFIED",  # Defaults to Google Vizier Bayesian Gaussian Process Bandit
    "automated_stopping_spec": {"median_automated_stopping_spec": {"use_elapsed_duration": True}},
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
| **Neural Architecture Search (NAS) Client Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/neural-architecture-search/nas-client](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/neural-architecture-search/nas-client) |
| **PyGlove Symbolic Search Spaces for NAS** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/neural-architecture-search/pyglove](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/neural-architecture-search/pyglove) |
| **NAS Pre-Built Search Spaces** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/neural-architecture-search/search-spaces](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/neural-architecture-search/search-spaces) |
| **REST API: studies & trials (Agent Platform Vizier)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.studies](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.studies) |
