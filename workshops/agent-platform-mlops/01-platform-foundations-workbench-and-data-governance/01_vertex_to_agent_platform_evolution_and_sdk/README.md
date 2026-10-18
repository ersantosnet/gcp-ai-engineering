# 🏛️ Lesson 01.1: Vertex AI to Gemini Enterprise Agent Platform Evolution & SDK Architecture

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Understanding how legacy Vertex AI services map to Gemini Enterprise Agent Platform namespaces (`aiplatform`, `vertexai`, REST `v1`/`v1beta1`, and Terraform) prevents broken imports and aligns IAM, quotas, and regional endpoints across traditional MLOps and generative agents.

---

## 🎯 Learning Objectives

By completing **Lesson 01.1: Vertex AI to Gemini Enterprise Agent Platform Evolution & SDK Architecture**, you will be able to:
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
    DEC["Architectural Decision:<br/>01.1"] --> OPT1["Option 1:<br/>High-Level Python SDK (`google.cloud.aiplatform`)"]
    DEC["Architectural Decision:<br/>01.1"] --> OPT2["Option 2:<br/>Low-Level GAPIC / gRPC Client (`aiplatform_v1`)"]
    DEC["Architectural Decision:<br/>01.1"] --> OPT3["Option 3:<br/>Declarative Infrastructure-as-Code (`Terraform`)"]
    DEC["Architectural Decision:<br/>01.1"] --> OPT4["Option 4:<br/>REST API (`v1` / `v1beta1`) & `gcloud ai` CLI"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **High-Level Python SDK (`google.cloud.aiplatform`)** | `aiplatform.init()` + Resource Classes | ~50ms client overhead | $0 SDK (Pay for Cloud resources) | Rich Pythonic abstractions (`CustomJob`, `Endpoint`, `FeatureOnlineStore`), built-in wait loops | Requires Python 3.9+ environment dependency management | Standard Python MLOps engineering, training scripts & CI/CD automation |
| **Low-Level GAPIC / gRPC Client (`aiplatform_v1`)** | `JobServiceClient`, `EndpointServiceClient` | ~15ms gRPC unary/stream | $0 SDK | Full protobuf control, async gRPC (`AsyncClient`), exact field-mask mutations | Verbose boilerplate dictionary/protobuf construction | High-throughput microservice control planes & custom platform tooling |
| **Declarative Infrastructure-as-Code (`Terraform`)** | `google_vertex_ai_*` resources | Declarative state sync | $0 OSS | Idempotent state drift detection, GitOps PR review for endpoints/pools/stores | Not suited for dynamic per-experiment training runs | Provisioning persistent infrastructure (`FeatureOnlineStore`, `PersistentResource`, `Endpoint`) |
| **REST API (`v1` / `v1beta1`) & `gcloud ai` CLI** | HTTP JSON / Shell CLI | ~30ms HTTP | $0 CLI | Zero Python dependencies, easy curl/bash diagnostics and quick inspection | Manual LRO (`operations.get`) polling required | Ad-hoc shell troubleshooting, language-agnostic webhooks & CI health checks |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

aiplatform.init(
    project="enterprise-mlops-prod",
    location="us-central1",
    staging_bucket="gs://enterprise-mlops-staging-us-central1",
    experiment="platform-sdk-benchmark",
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
| **Vertex AI to Gemini Enterprise Agent Platform Name Changes** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes) |
| **Machine Learning Python SDK Reference** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref) |
| **Install the Agent Platform SDK** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/start/install-sdk-ref](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/start/install-sdk-ref) |
| **Platform Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/overview) |
