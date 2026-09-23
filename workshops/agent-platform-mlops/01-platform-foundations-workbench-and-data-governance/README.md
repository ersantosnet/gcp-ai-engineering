# 📦 Module 01: Platform Evolution, Workbench, Colab Enterprise & Data Governance

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Master the transition from Vertex AI to Gemini Enterprise Agent Platform, compare the 4 interactive & headless notebook runtimes, and architect managed datasets with VPC-SC, PSC, and CMEK.

## 🎯 Learning Objectives

By completing **Module 01: Platform Evolution, Workbench, Colab Enterprise & Data Governance**, you will be able to:
1. Evaluate every competing architectural pattern on **Gemini Enterprise Agent Platform** for this MLOps domain using structured Pros/Cons/SLA/Cost decision matrices.
2. Execute the 4 hands-on sub-module demos (`demo.py` and `demo.ipynb`) and validate quantitative latency and TCO trade-offs.
3. Solve the 4 enterprise architecture & SDK engineering exercises (`exercise_and_solution.py`).

## 🛠️ Required Resources & Prerequisites

- **Local Execution (`--dry-run` Simulation Default):** Python `3.11+` (`uv` or `python3` with `pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` with $0 cloud cost.
- **Live GCP Sandbox (`--live` Mode):** Google Cloud Project with `aiplatform.googleapis.com` and `bigquery.googleapis.com` enabled.

---

## 🗺️ Sub-Modules in Module 01: Platform Evolution, Workbench, Colab Enterprise & Data Governance

- **[`01.1 — Lesson 01.1: Vertex AI to Gemini Enterprise Agent Platform Evolution & SDK Architecture`](./01_vertex_to_agent_platform_evolution_and_sdk/README.md)** ([`demo.py`](./01_vertex_to_agent_platform_evolution_and_sdk/demo.py) | [`demo.ipynb`](./01_vertex_to_agent_platform_evolution_and_sdk/demo.ipynb) | [`exercise_and_solution.py`](./01_vertex_to_agent_platform_evolution_and_sdk/exercise_and_solution.py))
- **[`01.2 — Lesson 01.2: Interactive Notebook Runtimes Compared — Colab Enterprise vs. Workbench Instances vs. BigQuery Studio`](./02_notebook_runtimes_colab_enterprise_vs_workbench/README.md)** ([`demo.py`](./02_notebook_runtimes_colab_enterprise_vs_workbench/demo.py) | [`demo.ipynb`](./02_notebook_runtimes_colab_enterprise_vs_workbench/demo.ipynb) | [`exercise_and_solution.py`](./02_notebook_runtimes_colab_enterprise_vs_workbench/exercise_and_solution.py))
- **[`01.3 — Lesson 01.3: Headless Scheduled Notebooks (`NotebookExecutionJob`) vs. Pipelines & Composer`](./03_headless_scheduled_notebooks_and_execution_jobs/README.md)** ([`demo.py`](./03_headless_scheduled_notebooks_and_execution_jobs/demo.py) | [`demo.ipynb`](./03_headless_scheduled_notebooks_and_execution_jobs/demo.ipynb) | [`exercise_and_solution.py`](./03_headless_scheduled_notebooks_and_execution_jobs/exercise_and_solution.py))
- **[`01.4 — Lesson 01.4: Managed Datasets (`TabularDataset`) vs. Direct BigQuery/GCS & Enterprise Security Controls (VPC-SC, PSC, CMEK)`](./04_managed_datasets_and_enterprise_security_controls/README.md)** ([`demo.py`](./04_managed_datasets_and_enterprise_security_controls/demo.py) | [`demo.ipynb`](./04_managed_datasets_and_enterprise_security_controls/demo.ipynb) | [`exercise_and_solution.py`](./04_managed_datasets_and_enterprise_security_controls/exercise_and_solution.py))

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
