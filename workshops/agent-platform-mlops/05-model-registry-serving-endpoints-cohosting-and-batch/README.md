# 📦 Module 05: Model Registry, Online Endpoints, `ScaleToZeroSpec`, Multi-Model Co-Hosting (`DeploymentResourcePool`) & Batch Inference

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Master the complete model governance and inference serving spectrum on Agent Platform: Model Registry versioning & aliases, Dedicated Online Endpoints (`min_replica_count >= 1` vs. `ScaleToZeroSpec`), Multi-Model Co-Hosting via `DeploymentResourcePool` (cutting multi-model serving costs by 70–90%), Custom Prediction Routines (`CPR`), `raw_predict` / `streamRawPredict`, and asynchronous `BatchPredictionJob`.

## 🎯 Learning Objectives

By completing **Module 05: Model Registry, Online Endpoints, `ScaleToZeroSpec`, Multi-Model Co-Hosting (`DeploymentResourcePool`) & Batch Inference**, you will be able to:
1. Evaluate every competing architectural pattern on **Gemini Enterprise Agent Platform** for this MLOps domain using structured Pros/Cons/SLA/Cost decision matrices.
2. Execute the 4 hands-on sub-module demos (`demo.py` and `demo.ipynb`) and validate quantitative latency and TCO trade-offs.
3. Solve the 4 enterprise architecture & SDK engineering exercises (`exercise_and_solution.py`).

## 🛠️ Required Resources & Prerequisites

- **Local Execution (`--dry-run` Simulation Default):** Python `3.11+` (`uv` or `python3` with `pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` with $0 cloud cost.
- **Live GCP Sandbox (`--live` Mode):** Google Cloud Project with `aiplatform.googleapis.com` and `bigquery.googleapis.com` enabled.

---

## 🗺️ Sub-Modules in Module 05: Model Registry, Online Endpoints, `ScaleToZeroSpec`, Multi-Model Co-Hosting (`DeploymentResourcePool`) & Batch Inference

- **[`05.1 — Lesson 05.1: Agent Platform Model Registry — Versioning, Aliases (`champion`/`challenger`) & Evaluation Slices`](./01_model_registry_versioning_aliases_and_evaluation_slices/README.md)** ([`demo.py`](./01_model_registry_versioning_aliases_and_evaluation_slices/demo.py) | [`demo.ipynb`](./01_model_registry_versioning_aliases_and_evaluation_slices/demo.ipynb) | [`exercise_and_solution.py`](./01_model_registry_versioning_aliases_and_evaluation_slices/exercise_and_solution.py))
- **[`05.2 — Lesson 05.2: Online Endpoints — Standard Autoscaling (`min_replica >= 1`) vs. `ScaleToZeroSpec` & Canary Traffic Splitting`](./02_online_endpoints_traffic_splitting_and_scale_to_zero/README.md)** ([`demo.py`](./02_online_endpoints_traffic_splitting_and_scale_to_zero/demo.py) | [`demo.ipynb`](./02_online_endpoints_traffic_splitting_and_scale_to_zero/demo.ipynb) | [`exercise_and_solution.py`](./02_online_endpoints_traffic_splitting_and_scale_to_zero/exercise_and_solution.py))
- **[`05.3 — Lesson 05.3: Multi-Model Co-Hosting (`DeploymentResourcePool`) vs. Dedicated Endpoints vs. Cloud Run vs. GKE`](./03_deployment_resource_pools_and_multi_model_cohosting/README.md)** ([`demo.py`](./03_deployment_resource_pools_and_multi_model_cohosting/demo.py) | [`demo.ipynb`](./03_deployment_resource_pools_and_multi_model_cohosting/demo.ipynb) | [`exercise_and_solution.py`](./03_deployment_resource_pools_and_multi_model_cohosting/exercise_and_solution.py))
- **[`05.4 — Lesson 05.4: Inference Protocols & Modes — Custom Prediction Routines (`CPR`) vs. `predict` vs. `raw_predict` vs. `streamRawPredict` & `BatchPredictionJob``](./04_custom_prediction_routines_raw_predict_and_batch_inference/README.md)** ([`demo.py`](./04_custom_prediction_routines_raw_predict_and_batch_inference/demo.py) | [`demo.ipynb`](./04_custom_prediction_routines_raw_predict_and_batch_inference/demo.ipynb) | [`exercise_and_solution.py`](./04_custom_prediction_routines_raw_predict_and_batch_inference/exercise_and_solution.py))

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
