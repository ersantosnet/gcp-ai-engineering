# 🏛️ Lesson 05.2: Online Endpoints — Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Not every online model receives 24/7 traffic. Internal enterprise tools, staging environments, and regional B2B models often sit idle 85% of the day. Agent Platform Online Endpoints support **Canary `traffic_split` rollouts** (`90%` champion / `10%` challenger) and **`ScaleToZeroSpec`** (`min_replica_count=0`), allowing you to trade cold-start latency for up to 85% lower serving bills.

---

## 🎯 Learning Objectives

By completing **Lesson 05.2: Online Endpoints — Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting**, you will be able to:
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
    DEC["Architectural Decision:<br/>05.2"] --> OPT1["Option 1:<br/>Dedicated Online `Endpoint` (`min_replica_count >= 1`)"]
    DEC["Architectural Decision:<br/>05.2"] --> OPT2["Option 2:<br/>Online `Endpoint` with `ScaleToZeroSpec` (`min_replica_count = 0`)"]
    DEC["Architectural Decision:<br/>05.2"] --> OPT3["Option 3:<br/>Canary / Blue-Green `traffic_split` on a Single `Endpoint`"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Dedicated Online `Endpoint` (`min_replica_count >= 1`)** | `endpoint.deploy(min_replica_count=2, max_replica_count=10)` | **0 ms cold start** (`~5–15ms` p99 inference) | Continuous hourly VM/GPU rate (\$140–\$900+/mo minimum) | Guaranteed warm replicas 24/7, zero cold-start spikes, supports Private Service Connect (PSC) & Dedicated DNS (`*.prediction.vertexai.goog`) | Pays for `min_replica_count` VMs 24/7 even during zero-traffic overnight hours | Customer-facing tier-1 production APIs with strict p99 latency SLAs (`<25ms`) |
| **Online `Endpoint` with `ScaleToZeroSpec` (`min_replica_count = 0`)** | `ScaleToZeroSpec(idle_scaledown_period='600s', min_scaleup_period='300s')` | **10 – 30s cold start** on first request after idle; `~8ms` when warm | **\$0 compute cost while scaled to zero!** | Eliminates idle VM charges during nights/weekends or for spiky B2B endpoints while retaining full `Endpoint` IAM, monitoring, and payload logging | First request after `idle_scaledown_period` waits for container spin-up | Spiky traffic workloads, internal enterprise applications, `dev`/`staging` endpoints, and regional low-QPS models |
| **Canary / Blue-Green `traffic_split` on a Single `Endpoint`** | `traffic_split={'deployed_model_a': 90, 'deployed_model_b': 10}` | 0 ms routing overhead | Sum of active replica pools for `A` and `B` | Zero client URL changes—the `Endpoint` load balancer splits live traffic deterministically and logs both models' predictions to BigQuery for side-by-side comparison | Runs replica pools for both `champion` and `challenger` during the canary evaluation window | Safe production rollouts and live shadow/canary validation |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Deploy Challenger with 10% Canary Traffic Split & ScaleToZeroSpec configuration
endpoint_deploy_spec = {
    "traffic_split": {"champion_deployed_id": 90, "challenger_deployed_id": 10},
    "scale_to_zero_spec": {"idle_scaledown_period": "600s", "min_scaleup_period": "300s"},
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
| **REST API: endpoints Resource, TrafficSplit & ScaleToZeroSpec** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints) |
| **REST API: endpoints.deployModel** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/deployModel](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/deployModel) |
