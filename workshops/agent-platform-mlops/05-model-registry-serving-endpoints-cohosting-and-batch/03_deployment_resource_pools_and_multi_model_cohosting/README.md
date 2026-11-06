# 🏛️ Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Imagine you train 50 regional demand-forecasting or tenant-specific fraud models—each only 50 MB in RAM and receiving 5 QPS. Deploying 50 separate Dedicated Endpoints (`min_replica_count=1`) would spin up 50 separate VMs costing **\$7,250/month** at <3% CPU utilization! **`DeploymentResourcePool` (Multi-Model Co-Hosting)** packs all 50 models onto a shared 2-node pool (~**\$290/month**), cutting serving TCO by **96%** with **0ms cold start**.

---

## 🎯 Learning Objectives

By completing **Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE**, you will be able to:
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
    DEC["Architectural Decision:<br/>05.3"] --> OPT1["Option 1:<br/>`DeploymentResourcePool` (Multi-Model Co-Hosting)"]
    DEC["Architectural Decision:<br/>05.3"] --> OPT2["Option 2:<br/>Dedicated `Endpoint` per Model (Isolated VMs)"]
    DEC["Architectural Decision:<br/>05.3"] --> OPT3["Option 3:<br/>Google Cloud Run (Custom FastAPI + Model Container)"]
    DEC["Architectural Decision:<br/>05.3"] --> OPT4["Option 4:<br/>Google Kubernetes Engine (GKE + Triton Inference Server)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`DeploymentResourcePool` (Multi-Model Co-Hosting)** | `aiplatform.DeploymentResourcePool.create()` shared across many `Endpoint`s | **0 ms cold start** (`~5–12ms` p99) | **Shared pool cost (~\$7–\$15/model/month when packing 20–50 models!)** | **Reduces multi-model serving TCO by 70–95%**, keeps all co-hosted models warm in memory, preserves independent `Endpoint` URLs and IAM per model | All co-hosted models share the underlying node pool's CPU/RAM ceiling (not suited for massive 70B LLM weights) | **Multi-tenant SaaS models, per-region/per-store tabular models (Scikit-Learn, XGBoost, LightGBM, small TF/ONNX)** |
| **Dedicated `Endpoint` per Model (Isolated VMs)** | 1 `DeployedModel` = 1 Dedicated VM Pool | 0 ms cold start | \$145–\$900+/mo **per model** | Complete hardware/memory isolation (zero noisy-neighbor risk), custom GPU/TPU per model | Prohibitively expensive when hosting dozens of lightweight tabular models | High-QPS flagship models or heavy GPU models that saturate a full machine |
| **Google Cloud Run (Custom FastAPI + Model Container)** | Serverless Knative Container | 0ms (warm) / 2–8s (cold start from 0) | Pay-per-request-millisecond + CPU/RAM | Sub-second scale-to-zero, arbitrary HTTP/gRPC middleware, custom multi-model dynamic GCS loader | Does not automatically get built-in Agent Platform `ModelDeploymentMonitoringJob` skew/drift pipelines without custom BQ logging | Custom microservice APIs combining business logic, third-party APIs, and lightweight inference |
| **Google Kubernetes Engine (GKE + Triton Inference Server)** | Self-Managed K8s + NVIDIA Triton | 0 ms cold start (`<3ms` dynamic batching) | Cluster node commitment (\$500–\$5,000+/mo) | Dynamic tensor batching, concurrent model execution on shared GPUs, model ensemble pipelines | Highest DevOps/SRE operational burden (cluster upgrades, HPA/KEDA tuning, Istio) | Mega-scale (>50,000 QPS) GPU fleet consolidation with dedicated Platform SRE teams |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Create a shared 2-node DeploymentResourcePool to co-host 25 regional XGBoost/Sklearn models
shared_pool = aiplatform.DeploymentResourcePool.create(
    deployment_resource_pool_id="regional-tabular-cohosting-pool-prod",
    machine_type="n1-standard-8",
    min_replica_count=2,
    max_replica_count=8,
    autoscaling_target_cpu_utilization=70,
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
| **REST API: deploymentResourcePools (Multi-Model Co-Hosting)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.deploymentResourcePools](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.deploymentResourcePools) |
| **REST API: QueryDeployedModels in a Resource Pool** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.deploymentResourcePools/queryDeployedModels](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.deploymentResourcePools/queryDeployedModels) |
