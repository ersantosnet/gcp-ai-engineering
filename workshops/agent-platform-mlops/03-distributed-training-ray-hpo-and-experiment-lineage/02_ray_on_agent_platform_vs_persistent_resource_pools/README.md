# 🏛️ Lesson 03.2: Compute Provisioning & Distributed Execution — Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Waiting 4 minutes for a cloud VM cluster to boot on every code iteration destroys ML developer productivity. Agent Platform solves this with two complementary capabilities: **`PersistentResource` Warm Pools** (which keep pre-booted CPU/GPU nodes ready for instant 0-second job attachment) and **Ray on Agent Platform (`RayCluster`)** for distributed Python actors, Ray Data preprocessing, and Ray Train/Tune.

---

## 🎯 Learning Objectives

By completing **Lesson 03.2: Compute Provisioning & Distributed Execution — Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools**, you will be able to:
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
    DEC["Architectural Decision:<br/>03.2"] --> OPT1["Option 1:<br/>Ray on Agent Platform (`RayCluster`)"]
    DEC["Architectural Decision:<br/>03.2"] --> OPT2["Option 2:<br/>`CustomJob` on a Warm `PersistentResource` Pool"]
    DEC["Architectural Decision:<br/>03.2"] --> OPT3["Option 3:<br/>Ephemeral On-Demand `CustomJob` (+ Spot / DWS)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Ray on Agent Platform (`RayCluster`)** | `vertex_ray.create_ray_cluster()` | **0s task dispatch** (once cluster is live) | Hourly node rate for Head + Worker pools | Native `@ray.remote` Python actors, heterogeneous CPU data workers + GPU training workers in one job, interactive Ray Dashboard & BigQuery connector | Cluster must be explicitly deleted or scaled down when experimentation ends | Distributed data preprocessing + PyTorch/XGBoost training, RLHF, and parallel batch inference |
| **`CustomJob` on a Warm `PersistentResource` Pool** | `CustomJob(..., persistent_resource_id=...)` | **~0–5s job start** (skips VM provisioning!) | Continuous hourly charge for the reserved `PersistentResource` pool | Eliminates 3–5 minute VM cold starts across back-to-back `CustomJob` runs and KFP pipeline steps | Requires sizing the shared pool capacity across team members | Iterative daily ML experimentation, rapid CI testing, and multi-step KFP pipelines sharing GPUs |
| **Ephemeral On-Demand `CustomJob` (+ Spot / DWS)** | `CustomJob` with `Scheduling.Strategy.SPOT` or `FLEX_start` | 2–5 min VM provisioning per run | **Up to 60–70% discount with Spot VMs** ($0 when idle) | Zero idle cost—cluster tears down immediately upon script exit; supports Dynamic Workload Scheduler (DWS) for scarce H100/L4 GPUs | Cold-start wait time on every submission; Spot VMs require checkpoint recovery (`AIP_CHECKPOINT_DIR`) | Scheduled nightly production retraining and long-running fault-tolerant training jobs |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Provision a warm PersistentResource pool so CustomJobs & RayClusters start in ~0 seconds
persistent_pool_spec = {
    "resource_pools": [
        {
            "id": "gpu-warm-pool-l4",
            "machine_spec": {"machine_type": "g2-standard-8", "accelerator_type": "NVIDIA_L4", "accelerator_count": 1},
            "replica_count": 2,
        }
    ]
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
| **REST API: persistentResources Warm Compute Pools** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.persistentResources](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.persistentResources) |
| **REST API: customJobs Scheduling (Spot & DWS)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.customJobs](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.customJobs) |
| **Supported Distributed ML Frameworks** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/supported-frameworks](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/supported-frameworks) |
