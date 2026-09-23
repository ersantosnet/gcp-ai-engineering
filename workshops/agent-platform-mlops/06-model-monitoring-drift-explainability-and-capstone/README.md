# 📦 Module 06: Model Monitoring (Training-Serving Skew vs. Drift), Explainable AI (`Shapley` vs. `IG` vs. `XRAI`) & Enterprise MLOps Capstone

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Close the production MLOps loop by configuring statistical Training-Serving Skew and Serving Prediction Drift monitors, choosing the mathematically optimal Explainable AI algorithm (`Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`) for Feature Attribution Drift, automating event-driven retraining pipelines, and building the End-to-End Enterprise MLOps Capstone.

## 🎯 Learning Objectives

By completing **Module 06: Model Monitoring (Training-Serving Skew vs. Drift), Explainable AI (`Shapley` vs. `IG` vs. `XRAI`) & Enterprise MLOps Capstone**, you will be able to:
1. Evaluate every competing architectural pattern on **Gemini Enterprise Agent Platform** for this MLOps domain using structured Pros/Cons/SLA/Cost decision matrices.
2. Execute the 4 hands-on sub-module demos (`demo.py` and `demo.ipynb`) and validate quantitative latency and TCO trade-offs.
3. Solve the 4 enterprise architecture & SDK engineering exercises (`exercise_and_solution.py`).

## 🛠️ Required Resources & Prerequisites

- **Local Execution (`--dry-run` Simulation Default):** Python `3.11+` (`uv` or `python3` with `pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` with $0 cloud cost.
- **Live GCP Sandbox (`--live` Mode):** Google Cloud Project with `aiplatform.googleapis.com` and `bigquery.googleapis.com` enabled.

---

## 🗺️ Sub-Modules in Module 06: Model Monitoring (Training-Serving Skew vs. Drift), Explainable AI (`Shapley` vs. `IG` vs. `XRAI`) & Enterprise MLOps Capstone

- **[`06.1 — Lesson 06.1: Production Model Monitoring — Training-Serving Skew Detection vs. Serving Prediction Drift Detection`](./01_model_monitoring_training_serving_skew_vs_prediction_drift/README.md)** ([`demo.py`](./01_model_monitoring_training_serving_skew_vs_prediction_drift/demo.py) | [`demo.ipynb`](./01_model_monitoring_training_serving_skew_vs_prediction_drift/demo.ipynb) | [`exercise_and_solution.py`](./01_model_monitoring_training_serving_skew_vs_prediction_drift/exercise_and_solution.py))
- **[`06.2 — Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI``](./02_explainable_ai_shapley_vs_integrated_gradients_vs_xrai/README.md)** ([`demo.py`](./02_explainable_ai_shapley_vs_integrated_gradients_vs_xrai/demo.py) | [`demo.ipynb`](./02_explainable_ai_shapley_vs_integrated_gradients_vs_xrai/demo.ipynb) | [`exercise_and_solution.py`](./02_explainable_ai_shapley_vs_integrated_gradients_vs_xrai/exercise_and_solution.py))
- **[`06.3 — Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance`](./03_automated_retraining_closed_loop_and_cost_governance/README.md)** ([`demo.py`](./03_automated_retraining_closed_loop_and_cost_governance/demo.py) | [`demo.ipynb`](./03_automated_retraining_closed_loop_and_cost_governance/demo.ipynb) | [`exercise_and_solution.py`](./03_automated_retraining_closed_loop_and_cost_governance/exercise_and_solution.py))
- **[`06.4 — Lesson 06.4: Enterprise Capstone — End-to-End Multi-Service MLOps System on Gemini Enterprise Agent Platform`](./04_capstone_end_to_end_enterprise_mlops_architecture/README.md)** ([`demo.py`](./04_capstone_end_to_end_enterprise_mlops_architecture/demo.py) | [`demo.ipynb`](./04_capstone_end_to_end_enterprise_mlops_architecture/demo.ipynb) | [`exercise_and_solution.py`](./04_capstone_end_to_end_enterprise_mlops_architecture/exercise_and_solution.py))

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
