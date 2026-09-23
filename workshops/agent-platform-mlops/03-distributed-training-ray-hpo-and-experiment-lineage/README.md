# 📦 Module 03: Distributed Training (`CustomJob` vs. Ray), Vizier HPO, NAS & ML Metadata Lineage

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Evaluate all compute and optimization paradigms for model training on Agent Platform: Pre-built vs. Custom Containers, Serverless CustomJob vs. Ray on Agent Platform (`RayCluster`), Ephemeral vs. Warm `PersistentResource` Pools, Agent Platform Vizier Black-Box HPO vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`), and Experiment Tracking (`Experiments` vs. `ML Metadata` vs. `TensorBoard`).

## 🎯 Learning Objectives

By completing **Module 03: Distributed Training (`CustomJob` vs. Ray), Vizier HPO, NAS & ML Metadata Lineage**, you will be able to:
1. Evaluate every competing architectural pattern on **Gemini Enterprise Agent Platform** for this MLOps domain using structured Pros/Cons/SLA/Cost decision matrices.
2. Execute the 4 hands-on sub-module demos (`demo.py` and `demo.ipynb`) and validate quantitative latency and TCO trade-offs.
3. Solve the 4 enterprise architecture & SDK engineering exercises (`exercise_and_solution.py`).

## 🛠️ Required Resources & Prerequisites

- **Local Execution (`--dry-run` Simulation Default):** Python `3.11+` (`uv` or `python3` with `pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` with $0 cloud cost.
- **Live GCP Sandbox (`--live` Mode):** Google Cloud Project with `aiplatform.googleapis.com` and `bigquery.googleapis.com` enabled.

---

## 🗺️ Sub-Modules in Module 03: Distributed Training (`CustomJob` vs. Ray), Vizier HPO, NAS & ML Metadata Lineage

- **[`03.1 — Lesson 03.1: Custom Training Paradigms — Pre-Built Containers vs. Custom Docker Containers vs. AutoML vs. BQML`](./01_custom_training_jobs_prebuilt_vs_custom_containers/README.md)** ([`demo.py`](./01_custom_training_jobs_prebuilt_vs_custom_containers/demo.py) | [`demo.ipynb`](./01_custom_training_jobs_prebuilt_vs_custom_containers/demo.ipynb) | [`exercise_and_solution.py`](./01_custom_training_jobs_prebuilt_vs_custom_containers/exercise_and_solution.py))
- **[`03.2 — Lesson 03.2: Compute Provisioning & Distributed Execution — Ray on Agent Platform (`RayCluster`) vs. Serverless `CustomJob` vs. `PersistentResource` Warm Pools`](./02_ray_on_agent_platform_vs_persistent_resource_pools/README.md)** ([`demo.py`](./02_ray_on_agent_platform_vs_persistent_resource_pools/demo.py) | [`demo.ipynb`](./02_ray_on_agent_platform_vs_persistent_resource_pools/demo.ipynb) | [`exercise_and_solution.py`](./02_ray_on_agent_platform_vs_persistent_resource_pools/exercise_and_solution.py))
- **[`03.3 — Lesson 03.3: Hyperparameter & Architecture Optimization — Agent Platform Vizier vs. `HyperparameterTuningJob` vs. Neural Architecture Search (`PyGlove`)`](./03_vizier_blackbox_hpo_vs_hyperparameter_tuning_jobs_and_nas/README.md)** ([`demo.py`](./03_vizier_blackbox_hpo_vs_hyperparameter_tuning_jobs_and_nas/demo.py) | [`demo.ipynb`](./03_vizier_blackbox_hpo_vs_hyperparameter_tuning_jobs_and_nas/demo.ipynb) | [`exercise_and_solution.py`](./03_vizier_blackbox_hpo_vs_hyperparameter_tuning_jobs_and_nas/exercise_and_solution.py))
- **[`03.4 — Lesson 03.4: Experiment Tracking & Lineage Compared — Agent Platform Experiments vs. ML Metadata (`MetadataStore`) vs. Managed TensorBoard`](./04_experiment_tracking_ml_metadata_and_managed_tensorboard/README.md)** ([`demo.py`](./04_experiment_tracking_ml_metadata_and_managed_tensorboard/demo.py) | [`demo.ipynb`](./04_experiment_tracking_ml_metadata_and_managed_tensorboard/demo.ipynb) | [`exercise_and_solution.py`](./04_experiment_tracking_ml_metadata_and_managed_tensorboard/exercise_and_solution.py))

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
