# BigQuery AI, ML, and Unstructured Data Architecture Hub

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Lectures Hub](../lectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Slides Hub](../slides/README.md) | [Official References](../references/README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md)

This directory holds the master workshop reference blueprint (`00`) and nine Architecture Decision Records (`01`–`09`), one per curriculum module. Each ADR records the production problem, design decision, alternatives rejected, Mermaid data and control topology, quantitative capacity limits, IAM and VPC Service Controls invariants, anti-patterns, and official BigQuery documentation links.

## Blueprint and ADR Directory

| Document | Module Scope | Core Architectural Decision | Companion Lecture |
| :--- | :--- | :--- | :--- |
| [Blueprint 00 — Gold Standard Workshop Blueprint](./00_gold_standard_workshop_blueprint.md) | Workshop-Wide (`00`–`09`) | Three-layer topology, 5-runtime portability, Org-Policy Terraform, `bq_ai_lab/` runtime, `fcntl.flock` ledger, and Showcase Studio (`127.0.0.1:8091`) | [Lectures Hub](../lectures/README.md) |
| [ADR 01 — GenAI SQL and Model Routing](./01_genai_sql_and_model_routing_adr.md) | [`01_generative_ai_and_managed_sql`](../01_generative_ai_and_managed_sql/) | Default vs. Cloud Resource connections, global vs. regional endpoint routing, pipe syntax `\|>`, `AI.COUNT_TOKENS`, and `MINIMIZE_COST` distillation boundaries | [Lecture 01](../lectures/01_generative_ai_and_managed_sql.md) |
| [ADR 02 — Unstructured ObjectRef and Document AI](./02_unstructured_objectref_and_docai_adr.md) | [`02_unstructured_and_multimodal_processing`](../02_unstructured_and_multimodal_processing/) | Object Tables (`CMETA`) vs. standard `ObjectRef` tables, VPC-SC direct access, parse-once `raw-docai` -> `AI.CHUNK_DOCUMENT`, and persistent `LANGUAGE python` UDFs | [Lecture 02](../lectures/02_unstructured_multimodal_and_document_intelligence.md) |
| [ADR 03 — Embeddings, AI Index, and Two-Stage RAG](./03_embeddings_ai_index_and_twostage_rag_adr.md) | [`03_embeddings_vector_search_and_rag`](../03_embeddings_vector_search_and_rag/) | `CREATE AI INDEX` vs. `CREATE VECTOR INDEX` mutual exclusivity, `IVF`/`TREE_AH` + `STORING()`, lexical `SEARCH INDEX`, and top-50 -> `AI.RANK` top-5 reranking | [Lecture 03](../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) |
| [ADR 04 — BQML TRANSFORM and TabFM 1.1](./04_bqml_transform_and_tabfm_adr.md) | [`04_bigquery_ml_and_foundation_models`](../04_bigquery_ml_and_foundation_models/) | Leakage-free `TRANSFORM(...)` pipelines, classical BQML vs. zero-shot `TabFM 1.1` caps (`128` cols / `80,000` rows / `10` classes), `AI.KEY_DRIVERS`, and `AI.CAUSAL_EFFECT` | [Lecture 04](../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) |
| [ADR 05 — TimesFM 3.0 Multivariate and ARIMA](./05_timesfm3_multivariate_and_arima_adr.md) | [`05_time_series_forecasting_and_anomalies`](../05_time_series_forecasting_and_anomalies/) | Zero-shot `TimesFM 3.0` (`330M` params) multivariate forecasting with covariates vs. `ARIMA_PLUS_XREG`/hierarchical models and `ML.DETECT_CHANGE_POINTS` | [Lecture 05](../lectures/05_time_series_timesfm3_and_anomaly_detection.md) |
| [ADR 06 — BigFrames Partial Ordering and Multimodal](./06_bigframes_partial_ordering_and_multimodal_adr.md) | [`06_bigquery_dataframes_bigframes`](../06_bigquery_dataframes_bigframes/) | `BigQueryOptions` from `bigframes`, `ordering_mode="partial"` + `repr_mode="deferred"`, `bbq.obj`/`bbq.ai` + `MultimodalEmbeddingGenerator`, and `@bpd.remote_function` | [Lecture 06](../lectures/06_bigquery_dataframes_bigframes_python.md) |
| [ADR 07 — BigLake, Spark Procedures, and GraphRAG](./07_biglake_spark_procedures_and_graphrag_adr.md) | [`07_notebooks_lakehouse_and_graph_bridges`](../07_notebooks_lakehouse_and_graph_bridges/) | BigLake GCS tables, Storage Read/Write API, Serverless Spark Stored Procedures (zero `local[*]`), cross-engine routing, and ISO GQL `GRAPH_TABLE` GraphRAG | [Lecture 07](../lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) |
| [ADR 08 — MLOps and DLP-Before-Model-Armor Gates](./08_mlops_dlp_before_model_armor_adr.md) | [`08_mlops_governance_and_safety_gates`](../08_mlops_governance_and_safety_gates/) | Point-in-time feature serving (`ML.FEATURES_AT_TIME`), Vertex Model Registry aliases, TFDV skew/drift + index coverage, and mandatory DLP v2 before Regional Model Armor | [Lecture 08](../lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) |
| [ADR 09 — Agentic MCP, ADK 2.x Workflow, and Studio](./09_agentic_mcp_adk2_workflow_and_studio_adr.md) | [`09_agentic_bigquery_mcp_and_capstone`](../09_agentic_bigquery_mcp_and_capstone/) | Managed BigQuery MCP (`9` tools, `3`-min/`3,000`-row/no-GQL caps), ADK 2.x graph `Workflow`, `BigQueryAgentAnalyticsPlugin`, and Showcase Studio (`127.0.0.1:8091`) | [Lecture 09](../lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) |

## Cross-Cutting System Map

The diagram below links the ten architectural planes documented across Blueprint `00` and ADRs `01` through `09`.

```mermaid
flowchart TB
    subgraph Entry["Entry and Showcase Layer"]
        C0["00_setup_and_bigquery_ai_compass.ipynb"]
        ST["BigQuery AI Showcase Studio on 127.0.0.1:8091"]
    end

    subgraph Runtime["Shared Runtime and IaC Layer"]
        LAB["bq_ai_lab - preflight, sql_guard, safety, pricing, ledger"]
        TF["infra Terraform - UBLA, Enforced PAP, Cloud Resource Connection"]
    end

    subgraph CoreSQL["BigQuery AI, Unstructured, and ML Planes"]
        M1["ADR 01 - GenAI SQL and Pipe Syntax"]
        M2["ADR 02 - ObjectRef and AI.PARSE_DOCUMENT"]
        M3["ADR 03 - AI Index, Vector Search, AI.RANK"]
        M4["ADR 04 - BQML TRANSFORM and TabFM 1.1"]
        M5["ADR 05 - TimesFM 3.0 and ARIMA_PLUS_XREG"]
    end

    subgraph ScaleAndAgents["Python, Lakehouse, Governance, and Agent Planes"]
        M6["ADR 06 - BigFrames 2.54 Partial Ordering"]
        M7["ADR 07 - BigLake, Spark Procs, GraphRAG"]
        M8["ADR 08 - Feature Serving and DLP before Model Armor"]
        M9["ADR 09 - Managed MCP and ADK 2.x Workflow"]
    end

    Entry --> Runtime
    Runtime --> CoreSQL
    CoreSQL --> ScaleAndAgents
    M8 --> M9
    M9 --> ST
```

## Non-Negotiable Architecture Rules

1. **Zero Local Simulation in Lessons:** All 36 lesson scripts execute live Google Cloud APIs (`--print-plan`, `--sql-dry-run`, or live run) and never import `studio/preview_fixtures.py`.
2. **DLP Before Model Armor:** Sensitive PII redaction through Cloud DLP v2 executes strictly ahead of Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`) using hyphenated AIP-122 template IDs (`bq-ai-workshop-dlp-deid` and `bq-ai-workshop-ma-guard`).
3. **Org-Policy Compliance:** Terraform sets `user_project_override = true`, `billing_project = var.project_id`, `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and creates zero static service account JSON keys.
4. **Static Guardrail Parity:** Every SQL pattern shown in these ADRs obeys `bq_ai_lab.sql_guard` and `tools/bq_dry_run.py` contracts, including `maximum_bytes_billed >= 50 MiB`, omitting `connection_id => 'DEFAULT'`, single-STRUCT `AI.IF((...))` and `AI.SCORE((...))`, and persistent dataset-scoped Python UDFs.
