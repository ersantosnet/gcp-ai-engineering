# 📦 Module 04: MLOps Pipelines (`KFP v2` vs. `TFX` vs. `Cloud Composer`), Execution Caching & Event-Driven Retraining

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Build reproducible, serverless ML pipelines on Agent Platform Pipelines (`PipelineJob`), compare lightweight Python components against containerized components and `google_cloud_pipeline_components`, evaluate KFP v2 vs. TFX vs. Cloud Composer vs. Cloud Workflows, and automate CI/CD promotion and drift-triggered retraining.

## 🎯 Learning Objectives

By completing **Module 04: MLOps Pipelines (`KFP v2` vs. `TFX` vs. `Cloud Composer`), Execution Caching & Event-Driven Retraining**, you will be able to:
1. Evaluate every competing architectural pattern on **Gemini Enterprise Agent Platform** for this MLOps domain using structured Pros/Cons/SLA/Cost decision matrices.
2. Execute the 4 hands-on sub-module demos (`demo.py` and `demo.ipynb`) and validate quantitative latency and TCO trade-offs.
3. Solve the 4 enterprise architecture & SDK engineering exercises (`exercise_and_solution.py`).

## 🛠️ Required Resources & Prerequisites

- **Local Execution (`--dry-run` Simulation Default):** Python `3.11+` (`uv` or `python3` with `pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` with $0 cloud cost.
- **Live GCP Sandbox (`--live` Mode):** Google Cloud Project with `aiplatform.googleapis.com` and `bigquery.googleapis.com` enabled.

---

## 🗺️ Sub-Modules in Module 04: MLOps Pipelines (`KFP v2` vs. `TFX` vs. `Cloud Composer`), Execution Caching & Event-Driven Retraining

- **[`04.1 — Lesson 04.1: KFP v2 Pipelines on Agent Platform — Lightweight `@dsl.component` vs. `@dsl.container_component` & Execution Caching`](./01_kfp_v2_pipelines_components_and_execution_caching/README.md)** ([`demo.py`](./01_kfp_v2_pipelines_components_and_execution_caching/demo.py) | [`demo.ipynb`](./01_kfp_v2_pipelines_components_and_execution_caching/demo.ipynb) | [`exercise_and_solution.py`](./01_kfp_v2_pipelines_components_and_execution_caching/exercise_and_solution.py))
- **[`04.2 — Lesson 04.2: Pre-Built `google_cloud_pipeline_components` (`GCPC`) vs. Custom Components & Champion/Challenger Quality Gates (`dsl.If`)`](./02_google_cloud_pipeline_components_and_conditional_dags/README.md)** ([`demo.py`](./02_google_cloud_pipeline_components_and_conditional_dags/demo.py) | [`demo.ipynb`](./02_google_cloud_pipeline_components_and_conditional_dags/demo.ipynb) | [`exercise_and_solution.py`](./02_google_cloud_pipeline_components_and_conditional_dags/exercise_and_solution.py))
- **[`04.3 — Lesson 04.3: Pipeline Orchestration Trade-Offs — Agent Platform Pipelines (`KFP v2`) vs. `TFX` vs. `Cloud Composer` (Airflow) vs. `Cloud Workflows``](./03_orchestration_tradeoffs_kfp_vs_tfx_vs_composer_vs_workflows/README.md)** ([`demo.py`](./03_orchestration_tradeoffs_kfp_vs_tfx_vs_composer_vs_workflows/demo.py) | [`demo.ipynb`](./03_orchestration_tradeoffs_kfp_vs_tfx_vs_composer_vs_workflows/demo.ipynb) | [`exercise_and_solution.py`](./03_orchestration_tradeoffs_kfp_vs_tfx_vs_composer_vs_workflows/exercise_and_solution.py))
- **[`04.4 — Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers`](./04_pipeline_scheduling_ci_cd_promotion_and_event_triggers/README.md)** ([`demo.py`](./04_pipeline_scheduling_ci_cd_promotion_and_event_triggers/demo.py) | [`demo.ipynb`](./04_pipeline_scheduling_ci_cd_promotion_and_event_triggers/demo.ipynb) | [`exercise_and_solution.py`](./04_pipeline_scheduling_ci_cd_promotion_and_event_triggers/exercise_and_solution.py))

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
