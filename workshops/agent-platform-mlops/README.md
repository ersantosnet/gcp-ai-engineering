# 🏛️ Traditional MLOps & Production Machine Learning on Gemini Enterprise Agent Platform

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

As **Vertex AI** evolves into the **Gemini Enterprise Agent Platform**, ML Architects and MLOps Engineers face a critical architectural challenge: **there is almost always more than one way to accomplish the same MLOps task on the platform**. Should you serve features from a **BigQuery-native `FeatureOnlineStore` (Optimized vs. Bigtable)**, a **Legacy `EntityType` Featurestore**, or an **In-Container Custom Prediction Routine (`CPR`)**? Should you index embeddings in **Vector Search 1.0 (ScaNN Batch vs. Streaming)**, **Agent Retrieval (Vector Search 2.0 Collections + Hybrid RRF + `VertexRanker`)**, **`RagManagedDb` (Spanner)**, or **BigQuery `VECTOR_SEARCH`**? Should you host 25 tabular models on **25 Dedicated Endpoints**, enable **`ScaleToZeroSpec`**, or pack them into a shared **`DeploymentResourcePool` (Multi-Model Co-Hosting)**?

This workshop is the definitive, hands-on architectural guide and engineering curriculum for **Traditional MLOps on Gemini Enterprise Agent Platform**, combining the **`01-module/01_sub_module/`** runnable code hierarchy (`README.md`, `demo.py`, `demo.ipynb`, `exercise_and_solution.py`) with executive **`architectures/`**, **`cheatsheets/`**, **`lectures/`**, and **`slides/`** decision hubs.

---

## 🎯 Learning Objectives

By completing this **6-Module, 24-Sub-Module Workshop**, you will be able to:
1. **Master Multi-Option Architectural Trade-Offs:** Navigate every major "More Than One Way To Do It" decision on **Gemini Enterprise Agent Platform** using quantitative Pros/Cons, p99 Latency, QPS, and TCO comparison tables.
2. **Design Leakage-Free Feature & Vector Pipelines:** Architect BigQuery-native `FeatureGroup` / `FeatureView` / `FeatureOnlineStore` (Optimized vs. Bigtable) and compare **Vector Search 1.0 (ScaNN)** against **Agent Retrieval (Vector Search 2.0)**.
3. **Orchestrate Distributed Training, Ray & Vizier HPO:** Choose between Serverless `CustomJob`, **Ray on Agent Platform (`RayCluster`)**, `PersistentResource` warm pools, **Vizier Multi-Objective Pareto Optimization**, and **Neural Architecture Search (`PyGlove`)**.
4. **Build Production KFP v2 Pipelines & Multi-Model Serving:** Compile cached `@dsl.pipeline` workflows, enforce `ModelEvaluation` champion/challenger quality gates, and optimize serving costs via **`DeploymentResourcePool` co-hosting** and **`ScaleToZeroSpec`**.
5. **Automate Closed-Loop Drift/Skew Monitoring & Explainability:** Configure **Training-Serving Skew**, **Prediction Drift**, and **Shapley Attribution Drift** monitors that automatically trigger retraining pipelines via Cloud Monitoring and Pub/Sub.

---

## 🛠️ Required Resources & Prerequisites

- **Local Execution Mode (`--dry-run`, Default — 100% Free):**
  - Python `3.11+` and [`uv`](https://docs.astral.sh/uv/) (or standard `python3` with `pandas`, `numpy`, `scikit-learn`, `matplotlib`).
  - All **24 `demo.py`** scripts, **24 `exercise_and_solution.py`** scripts, and **25 `.ipynb` notebooks** run locally in `<2 seconds` with deterministic latency/TCO simulation and full `google.cloud.aiplatform` / `kfp` SDK configuration generation.
- **Live Google Cloud Sandbox Mode (`--live` Optional):**
  - A Google Cloud Project with billing enabled and the **Vertex AI / Gemini Enterprise Agent Platform API** (`aiplatform.googleapis.com`), **BigQuery API** (`bigquery.googleapis.com`), and **Cloud Storage API** (`storage.googleapis.com`) enabled.
  - IAM Roles: `roles/aiplatform.user`, `roles/bigquery.dataEditor`, and `roles/storage.admin`.

---

## 🗺️ Workshop Curriculum & Architecture Map

```mermaid
flowchart TD
    subgraph HUB["Executive Reference Hubs (google-adk-agentcli Style)"]
        H1["architectures/<br/>6 Side-by-Side Mermaid Topologies"]
        H2["cheatsheets/<br/>5 Multi-Option Decision Matrices"]
        H3["lectures/ & slides/<br/>6 Synthesis Guides & 2 Marp Decks"]
    end

    subgraph MODS["6 Hands-On Modules × 4 Sub-Modules = 24 Runnable Lessons"]
        M1["Module 01: Platform Evolution, Workbench,<br/>Colab Enterprise & Security Controls"]
        M2["Module 02: Feature Store (BQ Optimized vs Bigtable)<br/>& Vector Search (1.0 ScaNN vs 2.0 Agent Retrieval)"]
        M3["Module 03: Distributed Training (CustomJob vs Ray),<br/>Vizier Multi-Objective HPO, NAS & ML Metadata"]
        M4["Module 04: MLOps Pipelines (KFP v2 vs TFX vs<br/>Composer), Caching & Event-Driven Retraining"]
        M5["Module 05: Model Registry, Online Endpoints,<br/>ScaleToZeroSpec, Co-Hosting Pools & CPR/Batch"]
        M6["Module 06: Model Monitoring (Skew vs Drift),<br/>Explainable AI (Shapley/IG/XRAI) & Capstone"]
    end

    HUB --> M1 --> M2 --> M3 --> M4 --> M5 --> M6
```

---

## ⚖️ Executive "More Than One Way To Do It" Master Index

| MLOps Capability | Option A (AI-Native / Low-Ops) | Option B (High-Throughput / Managed) | Option C (Custom / Fine-Grained Control) | Where Covered |
| :--- | :--- | :--- | :--- | :--- |
| **1. Interactive Notebooks** | **Colab Enterprise** (`NotebookRuntimeTemplate`) | **Agent Platform Workbench** (User-Managed VMs) | **Headless `NotebookExecutionJob`** (Scheduled) | [Module 01.2](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/01-platform-foundations-workbench-and-data-governance/02_notebook_runtimes_colab_enterprise_vs_workbench/README.md) & [01.3](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/01-platform-foundations-workbench-and-data-governance/03_headless_scheduled_notebooks_and_execution_jobs/README.md) |
| **2. Online Feature Store** | **BQ-Native `FeatureOnlineStore` (Optimized `<2ms`)** | **BQ-Native `FeatureOnlineStore` (Bigtable `~6ms`)** | **In-Container `CPR`** or **Legacy `EntityType`** | [Module 02.1](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/02-feature-store-and-vector-retrieval-architectures/01_bq_native_feature_store_feature_groups_and_views/README.md) & [02.2](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/02-feature-store-and-vector-retrieval-architectures/02_online_feature_serving_bigtable_vs_optimized_vs_legacy/README.md) |
| **3. Vector & Hybrid Search** | **Agent Retrieval / Vector Search 2.0** (`Collections` + Hybrid RRF + `VertexRanker`) | **Vector Search 1.0 (ScaNN)** (Batch vs. Streaming `IndexEndpoint`) | **`RagManagedDb` (Spanner)** or **BigQuery `VECTOR_SEARCH`** | [Module 02.3](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/02-feature-store-and-vector-retrieval-architectures/03_vector_search_1_scann_batch_vs_streaming_indexes/README.md) & [02.4](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/02-feature-store-and-vector-retrieval-architectures/04_agent_retrieval_vector_search_2_vs_ragmanageddb_vs_bq/README.md) |
| **4. Distributed Training** | **AutoML / BigQuery ML Export** | **Serverless `CustomJob`** (On-Demand vs. **`PersistentResource`**) | **Ray on Agent Platform (`RayCluster`)** | [Module 03.1](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/03-distributed-training-ray-hpo-and-experiment-lineage/01_custom_training_jobs_prebuilt_vs_custom_containers/README.md) & [03.2](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/03-distributed-training-ray-hpo-and-experiment-lineage/02_ray_on_agent_platform_vs_persistent_resource_pools/README.md) |
| **5. HPO & Architecture Search** | **Managed `HyperparameterTuningJob`** | **Agent Platform Vizier** (Ask-and-Tell + Multi-Objective Pareto) | **Neural Architecture Search (`NasJob` + `PyGlove`)** | [Module 03.3](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/03-distributed-training-ray-hpo-and-experiment-lineage/03_vizier_blackbox_hpo_vs_hyperparameter_tuning_jobs_and_nas/README.md) & [03.4](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/03-distributed-training-ray-hpo-and-experiment-lineage/04_experiment_tracking_ml_metadata_and_managed_tensorboard/README.md) |
| **6. Pipeline Orchestration** | **Agent Platform Pipelines (KFP v2 + `GCPC`)** | **TFX on Agent Platform Pipelines** | **Cloud Composer (Airflow)** or **Cloud Workflows** | [Module 04.1](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/04-mlops-pipelines-kfp-tfx-and-orchestration/01_kfp_v2_pipelines_components_and_execution_caching/README.md)–[04.4](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/04-mlops-pipelines-kfp-tfx-and-orchestration/04_pipeline_scheduling_ci_cd_promotion_and_event_triggers/README.md) |
| **7. Model Serving & Density** | **Online `Endpoint` + `ScaleToZeroSpec`** | **`DeploymentResourcePool` (Multi-Model Co-Hosting)** | **Async `BatchPredictionJob`** or **`CPR` (`raw_predict`)** | [Module 05.1](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/05-model-registry-serving-endpoints-cohosting-and-batch/01_model_registry_versioning_aliases_and_evaluation_slices/README.md)–[05.4](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/05-model-registry-serving-endpoints-cohosting-and-batch/04_custom_prediction_routines_raw_predict_and_batch_inference/README.md) |
| **8. Drift, Skew & XAI** | **Serving Prediction Drift** (No baseline needed) | **Training-Serving Skew** (BigQuery/GCS baseline) | **Shapley vs. Integrated Gradients vs. XRAI Attribution Drift** | [Module 06.1](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/06-model-monitoring-drift-explainability-and-capstone/01_model_monitoring_training_serving_skew_vs_prediction_drift/README.md)–[06.4](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/06-model-monitoring-drift-explainability-and-capstone/04_capstone_end_to_end_enterprise_mlops_architecture/README.md) |

---

## 📂 Repository Structure

- **Master Setup & Decision Simulator Notebook:** [`00_setup_and_decision_compass.ipynb`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/00_setup_and_decision_compass.ipynb)
- **Visual Architecture Blueprints (`architectures/`):**
  1. [`01_end_to_end_mlops_lifecycle_blueprint.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/architectures/01_end_to_end_mlops_lifecycle_blueprint.md)
  2. [`02_feature_store_topologies_bq_vs_legacy_vs_cpr.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/architectures/02_feature_store_topologies_bq_vs_legacy_vs_cpr.md)
  3. [`03_vector_search_1_vs_2_vs_ragmanageddb_vs_bq.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/architectures/03_vector_search_1_vs_2_vs_ragmanageddb_vs_bq.md)
  4. [`04_distributed_training_custom_vs_ray_vs_persistent.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/architectures/04_distributed_training_custom_vs_ray_vs_persistent.md)
  5. [`05_serving_endpoints_scale_to_zero_vs_cohosting_vs_batch.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/architectures/05_serving_endpoints_scale_to_zero_vs_cohosting_vs_batch.md)
  6. [`06_monitoring_skew_drift_explainability_and_retraining.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/architectures/06_monitoring_skew_drift_explainability_and_retraining.md)
- **Multi-Option Decision Matrices (`cheatsheets/`):**
  1. [`master_multi_option_decision_matrices.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/cheatsheets/master_multi_option_decision_matrices.md)
  2. [`feature_store_and_vector_retrieval_matrix.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/cheatsheets/feature_store_and_vector_retrieval_matrix.md)
  3. [`training_hpo_and_pipeline_orchestration_matrix.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/cheatsheets/training_hpo_and_pipeline_orchestration_matrix.md)
  4. [`model_serving_cohosting_and_monitoring_matrix.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/cheatsheets/model_serving_cohosting_and_monitoring_matrix.md)
  5. [`vertex_ai_to_agent_platform_terminology_map.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/cheatsheets/vertex_ai_to_agent_platform_terminology_map.md)
- **Synthesis Lectures (`lectures/`) & Slide Decks (`slides/`):**
  - [`lectures/01_platform_foundations_and_notebook_runtimes.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/lectures/01_platform_foundations_and_notebook_runtimes.md) through [`lectures/06_monitoring_drift_explainability_and_governance.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/lectures/06_monitoring_drift_explainability_and_governance.md)
  - [`slides/deck_01_foundations_features_vector_and_training.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/slides/deck_01_foundations_features_vector_and_training.md) & [`slides/deck_02_pipelines_serving_cohosting_and_monitoring.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/agent-platform-mlops/slides/deck_02_pipelines_serving_cohosting_and_monitoring.md)

---

## ⚡ Quick Verification Command

```bash
python3 workshops/agent-platform-mlops/data/verify_all_mlops_lessons.py
```

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

| Topic | Official Documentation URL |
| :--- | :--- |
| **Platform Overview & Vertex AI Name Changes** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes) |
| **Agent Platform Pipelines (`KFP` & `TFX`)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) |
| **Vector Search 1.0 (ScaNN) Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/overview) |
| **Agent Retrieval (Vector Search 2.0)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview) |
| **Machine Learning Python SDK Reference** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref) |
