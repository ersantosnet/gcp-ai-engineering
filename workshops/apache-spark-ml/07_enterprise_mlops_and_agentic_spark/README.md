# Module 07 — Enterprise MLOps & Agentic Spark Operations: `transformWithState`, Vertex AI Feature Store, KFP v2, Public Managed Spark MCP & Google ADK 2.x Capstone

> **Module Scope:** **4 Cloud-Native Lessons (`07.1`–`07.4`) + 100-Point Automated Grader (`07.4/grade.py`)** · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.2` over gRPC Spark Connect), Vertex AI `FeatureOnlineStore`, Vertex AI Pipelines (`kfp` v2 `DataprocPySparkBatchOp`), Hosted Google Cloud MCP (`https://dataproc.googleapis.com/mcp` & `https://bigquery.googleapis.com/mcp`), and Google ADK `2.x` (`google.adk.workflow.Workflow`) · **Zero Local JVM Fallback**

## 💡 Executive Overview

Module 07 closes the production lifecycle loop from real-time streaming feature generation to autonomous, human-governed Lakehouse reliability engineering.

Training a high-accuracy distributed model in isolation does not guarantee production reliability unless:
1. **Real-Time & Historical Features Share Zero Logic Skew (`07.1`):** Rolling behavioral features computed via Spark 4.2 Structured Streaming (`transformWithState` and `StatefulProcessor` over RocksDB) land in BigLake Iceberg for point-in-time historical training and sync directly to **Vertex AI `FeatureOnlineStore`** for low-latency online serving.
2. **Distribution Drift Automatically Triggers Reproducible Serverless Retraining (`07.2`):** Population Stability Index ($\text{PSI}$) monitoring gates a 4-stage **Vertex AI Pipelines (KFP v2)** DAG that launches a hyphenated `DataprocPySparkBatchOp` Serverless Spark training batch, logs experiment metrics, and promotes blessed Challenger models to **Vertex AI Model Registry** via `aiplatform.Model.upload`.
3. **Autonomous SRE & FinOps Agents Operate Through Governed First-Party MCP Endpoints (`07.3`):** Google ADK `LlmAgent` instances powered by `gemini-3.8-flash` inspect live Serverless Spark batches and BigQuery Lakehouse tables through Google Cloud's public hosted **Model Context Protocol (MCP)** endpoints (`https://dataproc.googleapis.com/mcp` and `https://bigquery.googleapis.com/mcp`) using `McpToolset`, `StreamableHTTPConnectionParams`, OAuth 2.0 `x-goog-user-project` quota headers, and IAM `roles/mcp.toolUser`.
4. **End-to-End Self-Healing Lakehouse Orchestration Runs as a Deterministic ADK 2.x Graph (`07.4`):** The 100-point Capstone integrates `google.adk.workflow.Workflow` (`FunctionNode`, parallel `LlmAgent` diagnostic branches, `JoinNode`), Cloud DLP PII redaction, Model Armor prompt-injection screening, KFP retraining spec validation, and owner-scoped teardown (`teardown_owner`), verified by `07.4/grade.py` (`100 / 100`).

## 🏗️ Module 07 Cloud-Native Architecture

```mermaid
flowchart TB
    subgraph StreamPlane["07.1 Spark 4.2 Stateful Streaming & Feature Parity Plane"]
        Events["Watermarked Event Stream<br/>(withWatermark + availableNow)"]
        TWS["StatefulProcessor (transformWithState)<br/>(RocksDB ValueState + Event-Time Timers)"]
        Iceberg["BigLake Iceberg Gold Feature Table<br/>(project_lakehouse.gold.streaming_taxi_features)"]
        FOS["Vertex AI FeatureOnlineStore<br/>(FeatureGroup + FeatureView Low-Latency Sync)"]
    end

    subgraph MLOpsPlane["07.2 Drift Gate & Vertex AI Pipelines KFP v2 Plane"]
        PSI["Population Stability Index Drift Gate<br/>(10-Bin Quantile PSI >= 0.25)"]
        KFP["KFP v2 Retraining Pipeline<br/>(DataprocPySparkBatchOp + Hyphenated batch_id)"]
        Registry["Vertex AI Experiments & Model Registry<br/>(aiplatform.log_metrics + Model.upload)"]
    end

    subgraph MCPPlane["07.3 Public Google Cloud Hosted MCP Plane"]
        SparkMCP["Managed Spark MCP Server<br/>(https://dataproc.googleapis.com/mcp)"]
        BQMCP["BigQuery Lakehouse MCP Server<br/>(https://bigquery.googleapis.com/mcp)"]
        IAM["Zero-Trust OAuth & IAM Guardrails<br/>(x-goog-user-project + roles/mcp.toolUser)"]
    end

    subgraph CapstonePlane["07.4 Google ADK 2.x Workflow Capstone & 100-Pt Grader"]
        FN1["FunctionNode: Streaming Parity & PSI Drift Gate"]
        FN2["FunctionNode: Cloud DLP & Model Armor Safety Gate"]
        Agents["Parallel LlmAgent Branches<br/>(gemini-3.8-flash SRE + gemini-3.5-flash-lite FinOps)"]
        Join["JoinNode: Synchronize Multi-Agent Diagnostics"]
        FN3["FunctionNode: Challenger Promotion & Zero-Orphan Teardown"]
        Grade["Automated Capstone Grader<br/>(07.4/grade.py -> 100 / 100 PASS)"]
    end

    Events --> TWS --> Iceberg --> FOS
    Iceberg --> PSI --> KFP --> Registry
    IAM --> SparkMCP
    IAM --> BQMCP
    FN1 --> FN2 --> Agents --> Join --> FN3 --> Grade
    SparkMCP --> Agents
    BQMCP --> Agents
```

## 📚 Module 07 Lesson Map (`07.1` – `07.4`)

Each lesson directory contains a comprehensive `>= 150`-line conceptual `README.md`, a 5-badge 8-stage executed `.ipynb` notebook (including Stage 5 **"💥 Break-It at Scale"**), a headless-safe `demo.py` script, a fast-failing `exercise.py` stub (`< 0.15s` startup), and a complete `solution.py` (plus `grade.py` in Lesson `07.4`).

| Lesson | Topic & Engineering Focus | Primary Spark 4.2, Vertex AI, MCP & ADK 2.x APIs | Key Production Guardrail |
| :--- | :--- | :--- | :--- |
| **[`07.1`](./07.1_structured_streaming_transformwithstate_and_feature_store/README.md)** | **Structured Streaming `transformWithState` & Vertex AI Feature Store** | `pyspark.sql.streaming.StatefulProcessor`, `StatefulProcessorHandle`, `transformWithState`, `withWatermark`, `availableNow`, `FeatureOnlineStore`, `FeatureGroup`, `FeatureView` | Event-time watermark timer eviction & online/offline feature parity |
| **[`07.2`](./07.2_vertex_pipelines_kfp_and_model_registry/README.md)** | **Vertex AI Pipelines (KFP v2), PSI Drift & Model Registry** | `kfp.dsl`, `kfp.compiler`, `DataprocPySparkBatchOp`, `aiplatform.start_run`, `aiplatform.log_metrics`, `aiplatform.Model.upload`, `validate_batch_id`, `sanitize_batch_id` | Strict RFC-1035 hyphenated `batch_id` (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`) |
| **[`07.3`](./07.3_managed_spark_and_bigquery_mcp_servers/README.md)** | **Public Managed Spark & BigQuery Hosted MCP Servers** | `https://dataproc.googleapis.com/mcp`, `https://bigquery.googleapis.com/mcp`, `McpToolset`, `StreamableHTTPConnectionParams`, `LlmAgent`, `gemini-3.8-flash` | Mandatory `x-goog-user-project` header, `roles/mcp.toolUser` & read-only `tool_filter` |
| **[`07.4`](./07.4_adk2_agentic_lakehouse_ml_capstone/README.md)** | **Google ADK 2.x Agentic Lakehouse ML Capstone (`grade.py`)** | `google.adk.workflow.Workflow`, `FunctionNode`, `JoinNode`, `LlmAgent`, `McpToolset`, Cloud DLP, `ModelArmor`, `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-2` | Scoped state (`user:`, `app:`, `temp:`), DLP + Model Armor gate & `100 / 100` `grade.py` |

## 🗂️ Direct Artifact Index by Lesson

The table below provides direct relative links to every runnable notebook, Python script, and automated grader in Module 07:

| Lesson ID | Lesson Guide (`README.md`) | 5-Badge Cloud Notebook (`.ipynb`) | Headless CLI Demo (`demo.py`) | Learner Stub (`exercise.py`) | Reference Solution (`solution.py`) | Capstone Grader (`grade.py`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`07.1`** | [`README.md`](./07.1_structured_streaming_transformwithstate_and_feature_store/README.md) | [`07.1_structured_streaming_transformwithstate_and_feature_store.ipynb`](./07.1_structured_streaming_transformwithstate_and_feature_store/07.1_structured_streaming_transformwithstate_and_feature_store.ipynb) | [`demo.py`](./07.1_structured_streaming_transformwithstate_and_feature_store/demo.py) | [`exercise.py`](./07.1_structured_streaming_transformwithstate_and_feature_store/exercise.py) | [`solution.py`](./07.1_structured_streaming_transformwithstate_and_feature_store/solution.py) | — |
| **`07.2`** | [`README.md`](./07.2_vertex_pipelines_kfp_and_model_registry/README.md) | [`07.2_vertex_pipelines_kfp_and_model_registry.ipynb`](./07.2_vertex_pipelines_kfp_and_model_registry/07.2_vertex_pipelines_kfp_and_model_registry.ipynb) | [`demo.py`](./07.2_vertex_pipelines_kfp_and_model_registry/demo.py) | [`exercise.py`](./07.2_vertex_pipelines_kfp_and_model_registry/exercise.py) | [`solution.py`](./07.2_vertex_pipelines_kfp_and_model_registry/solution.py) | — |
| **`07.3`** | [`README.md`](./07.3_managed_spark_and_bigquery_mcp_servers/README.md) | [`07.3_managed_spark_and_bigquery_mcp_servers.ipynb`](./07.3_managed_spark_and_bigquery_mcp_servers/07.3_managed_spark_and_bigquery_mcp_servers.ipynb) | [`demo.py`](./07.3_managed_spark_and_bigquery_mcp_servers/demo.py) | [`exercise.py`](./07.3_managed_spark_and_bigquery_mcp_servers/exercise.py) | [`solution.py`](./07.3_managed_spark_and_bigquery_mcp_servers/solution.py) | — |
| **`07.4`** | [`README.md`](./07.4_adk2_agentic_lakehouse_ml_capstone/README.md) | [`07.4_adk2_agentic_lakehouse_ml_capstone.ipynb`](./07.4_adk2_agentic_lakehouse_ml_capstone/07.4_adk2_agentic_lakehouse_ml_capstone.ipynb) | [`demo.py`](./07.4_adk2_agentic_lakehouse_ml_capstone/demo.py) | [`exercise.py`](./07.4_adk2_agentic_lakehouse_ml_capstone/exercise.py) | [`solution.py`](./07.4_adk2_agentic_lakehouse_ml_capstone/solution.py) | [`grade.py`](./07.4_adk2_agentic_lakehouse_ml_capstone/grade.py) |

## 🧠 Key Intuitions & Systems Invariants

1. **Event-Time Watermarks & Bounded RocksDB Eviction (`07.1`):**
   Structured Streaming advances the watermark monotonically as `max(prev_watermark, max_event_time - delay_threshold)` so late arrivals within the window still update rolling features, while `StatefulProcessor.handleExpiredTimer` evicts idle keys before RocksDB state grows without bound. Go deeper: [Optimizer zoo (`04/04` — EWMA)](../../../learning/04-gradient-descent/04_optimizer_zoo.ipynb) · [Math Concept Index (`concept_index.md`)](../../../learning/00-math-for-ai/concept_index.md).
2. **Population Stability Index (`PSI`) Drift Gate (`07.2`):**
   Across `B = 10` training quantile bins smoothed by $\varepsilon = 10^{-6}$, $\text{PSI} = \sum_{b=1}^{B} (p_b - q_b)\ln\frac{p_b + \varepsilon}{q_b + \varepsilon}$ measures symmetric KL divergence between baseline ($p$) and live ($q$) traffic (`< 0.10` stable, `0.10–0.25` monitor, `>= 0.25` triggers KFP v2 `DataprocPySparkBatchOp` retraining). Go deeper: [Probability and information (`00/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [From EDA to data contracts (`01/06`)](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) · [LLMOps lifecycle (`18/05`)](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb).
3. **Champion-Challenger Pareto Promotion Gate (`07.2` & `07.4`):**
   A retrained challenger replaces the active model in Vertex AI Model Registry (`aiplatform.Model.upload`) only when held-out `PR-AUC` beats the champion by at least `min_delta` **and** calibration error (`Brier` / `RMSE`) does not regress. Go deeper: [Statistics for evaluation (`00/04`)](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Regression evals in CI (`14/05`)](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb).
4. **Governed MCP Allowlists & ADK 2.x `JoinNode` Synchronization (`07.3` & `07.4`):**
   `google.adk.workflow.Workflow` pairs read-only `McpToolset` `tool_filter` allowlists (`x-goog-user-project` + `roles/mcp.toolUser`) with a `JoinNode` fan-in barrier so promotion and `teardown_owner` execute only after both `https://dataproc.googleapis.com/mcp` and `https://bigquery.googleapis.com/mcp` diagnostics succeed. Go deeper: [Multi-agent patterns (`16/04`)](../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) · [MCP and A2A (`16/05`)](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

```python
watermark_ts = max(prev_watermark_ts, batch_max_event_ts - watermark_delay)
psi = float(np.sum((p - q) * np.log((p + 1e-6) / (q + 1e-6))))  # >= 0.25 -> trigger retraining
promote = (challenger_pr_auc >= champion_pr_auc + min_delta) and (challenger_brier <= champion_brier)
```

## 🚀 Quickstart & Verification Commands

```bash
# 1. Run any Lesson 07.1-07.4 CLI demo or solution
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/demo.py

# 2. Run the 100-Point Module 07.4 Capstone Automated Grader
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.4_adk2_agentic_lakehouse_ml_capstone/grade.py

# 3. Validate all Module 07 notebooks, Markdown, links, retired models, and Ruff lint
python3 tools/check_notebooks.py --require-executed workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark
python3 tools/check_markdown.py workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark
python3 tools/check_links.py workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark
python3 tools/check_retired_models.py workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark
```

## 🔗 Companion Reference Hub Files

- **Textbook Chapter:** [`../lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md`](../lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md)
- **Architecture Blueprint:** [`../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md`](../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md)
- **FinOps & Teardown Cheatsheet:** [`../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md`](../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md)
- **Slide Deck 03:** [`../slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md`](../slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md)
