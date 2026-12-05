# BigQuery AI, ML, and Unstructured Data Lecture Hub

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Architectures Hub](../architectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Slides Hub](../slides/README.md) | [Official References](../references/README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md)

This hub collects nine textbook-depth chapters paired with the nine curriculum modules in `workshops/bigquery-ai-ml-bigframes/`. Each chapter establishes the mental model, intuition-first math and sizing rules, BigQuery engine internals, multi-industry SQL and Python implementations, break-it forensics, architectural trade-offs, self-check review questions with worked solutions, and natural links to official Google Cloud documentation.

## Curriculum Reading Sequence

Every lecture maps directly to one industry vertical, its executable lesson bundle, its companion Architecture Decision Record (ADR), and foundational mathematics notebooks in [`learning/00-math-for-ai/`](../../../learning/00-math-for-ai/concept_index.md).

| Chapter | Industry Vertical | Module Alignment | Companion ADR | Foundational Bridge |
| :--- | :--- | :--- | :--- | :--- |
| [Lecture 01 — Generative AI and Managed SQL](./01_generative_ai_and_managed_sql.md) | Retail and Global E-Commerce | [`01_generative_ai_and_managed_sql`](../01_generative_ai_and_managed_sql/) (`01.1`–`01.4`) | [ADR 01](../architectures/01_genai_sql_and_model_routing_adr.md) | [Tokenization](../../../learning/07-tokenization/) · [Prompt Engineering](../../../learning/12-prompt-and-context-engineering/) |
| [Lecture 02 — Unstructured, Multimodal, and Document Intelligence](./02_unstructured_multimodal_and_document_intelligence.md) | Insurance, Financial Filings, and Media | [`02_unstructured_and_multimodal_processing`](../02_unstructured_and_multimodal_processing/) (`02.1`–`02.4`) | [ADR 02](../architectures/02_unstructured_objectref_and_docai_adr.md) | [NLP Foundations](../../../learning/10-nlp-foundations/) · [Multimodal AI](../../../learning/20-multimodal-ai/) |
| [Lecture 03 — Embeddings, AI Indexes, Vector Search, and RAG](./03_embeddings_ai_indexes_vector_search_and_rag.md) | Capital Markets and Equity Research | [`03_embeddings_vector_search_and_rag`](../03_embeddings_vector_search_and_rag/) (`03.1`–`03.5`) | [ADR 03](../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) | [Embeddings](../../../learning/08-embeddings/) · [RAG](../../../learning/13-retrieval-augmented-generation/) · [Linear Algebra](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) |
| [Lecture 04 — BigQuery ML and TabFM 1.1 Foundation Models](./04_bigquery_ml_and_tabfm_foundation_models.md) | FinTech, Healthcare, and Digital Media | [`04_bigquery_ml_and_foundation_models`](../04_bigquery_ml_and_foundation_models/) (`04.1`–`04.5`) | [ADR 04](../architectures/04_bqml_transform_and_tabfm_adr.md) | [Supervised Learning](../../../learning/02-supervised-learning/) · [Unsupervised Learning](../../../learning/03-unsupervised-learning/) · [Calculus](../../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) |
| [Lecture 05 — Time-Series Forecasting, TimesFM 3.0, and Anomalies](./05_time_series_timesfm3_and_anomaly_detection.md) | Supply Chain, Demand, and Energy IoT | [`05_time_series_forecasting_and_anomalies`](../05_time_series_forecasting_and_anomalies/) (`05.1`–`05.4`) | [ADR 05](../architectures/05_timesfm3_multivariate_and_arima_adr.md) | [Statistics](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Attention and Transformers](../../../learning/06-attention-and-transformers/) |
| [Lecture 06 — BigQuery DataFrames (BigFrames) in Python](./06_bigquery_dataframes_bigframes_python.md) | Telecom and Urban Mobility | [`06_bigquery_dataframes_bigframes`](../06_bigquery_dataframes_bigframes/) (`06.1`–`06.4`) | [ADR 06](../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) | [Vectorized Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed Aggregation](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) |
| [Lecture 07 — Colab Enterprise, BigLake, Spark, and GraphRAG](./07_colab_enterprise_biglake_spark_and_graphrag.md) | Logistics, Geospatial, and Fraud Graphs | [`07_notebooks_lakehouse_and_graph_bridges`](../07_notebooks_lakehouse_and_graph_bridges/) (`07.1`–`07.3`) | [ADR 07](../architectures/07_biglake_spark_procedures_and_graphrag_adr.md) | [Distributed Aggregation](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Apache Spark ML Workshop](../../apache-spark-ml/) · [GraphRAG Workshop](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/) |
| [Lecture 08 — MLOps, Feature Serving, Monitoring, and Safety Gates](./08_mlops_feature_serving_monitoring_and_safety_gates.md) | Regulated Banking and Platform Engineering | [`08_mlops_governance_and_safety_gates`](../08_mlops_governance_and_safety_gates/) (`08.1`–`08.4`) | [ADR 08](../architectures/08_mlops_dlp_before_model_armor_adr.md) | [Probability and Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Guardrails and LLMOps](../../../learning/18-guardrails-security-and-llmops/) · [Model Armor Workshop](../../model-armor/) |
| [Lecture 09 — Agentic BigQuery, Managed MCP, Skills, and Capstone](./09_agentic_bigquery_mcp_skills_and_capstone.md) | Cross-Industry Capstone | [`09_agentic_bigquery_mcp_and_capstone`](../09_agentic_bigquery_mcp_and_capstone/) (`09.1`–`09.3`) | [ADR 09](../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) | [Agents and Tool Use](../../../learning/16-agents-and-tool-use/) · [Evaluation and LLM-as-Judge](../../../learning/14-evaluation-and-llm-as-judge/) |

## Pedagogical Flow

The sequence deliberately introduces declarative SQL AI and unstructured data pipelines before tabular foundation models, time-series forecasting, Python DataFrames, cross-engine lakehouse bridges, production safety gates, and graph-based ADK 2.x agentic orchestration.

```mermaid
flowchart LR
    L1["01 GenAI SQL - Retail"] --> L2["02 Unstructured and DocAI - Insurance"]
    L2 --> L3["03 Embeddings, AI Index and RAG - Markets"]
    L3 --> L4["04 BQML and TabFM 1.1 - FinTech"]
    L4 --> L5["05 Time Series and TimesFM 3.0 - IoT"]
    L5 --> L6["06 BigFrames Python - Telecom"]
    L6 --> L7["07 Lakehouse, Spark and GraphRAG - Logistics"]
    L7 --> L8["08 MLOps and Safety Gates - Banking"]
    L8 --> L9["09 Agentic MCP and Capstone - Cross-Industry"]
```

## Shared Engineering Invariants

Every chapter reinforces six live-cloud operational standards enforced across the workshop runtime (`bq_ai_lab/`), SQL dry-run suite (`tools/bq_dry_run.py`), and Showcase Studio (`127.0.0.1:8091`):

1. **Canonical Active Models:** Every SQL query, BigFrames call, and agent workflow uses `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-3.8-live`, `gemini-embedding-2`, `text-embedding-005`, or `multimodalembedding@001`.
2. **Billing Protection:** Interactive SQL jobs set `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default) to account for BigQuery's `10 MiB` per-table minimum charge and always bill the caller's project rather than `bigquery-public-data`.
3. **Empirically Verified SQL Contracts:** Omit `connection_id` for default connections instead of writing `connection_id => 'DEFAULT'`, pass single-STRUCT prompts `((...))` to `AI.IF` and `AI.SCORE`, pass positional `'column_to_rank', 'query'` to `AI.RANK`, declare persistent dataset-scoped `LANGUAGE python` UDFs, and parse once into `raw-docai` before calling `AI.CHUNK_DOCUMENT`.
4. **Mandatory Safety Gate Ordering:** Every RAG, unstructured extraction, and agent turn runs Cloud DLP v2 de-identification strictly before Regional Model Armor screening (`modelarmor.{region}.rep.googleapis.com`).
5. **Cloud-Native Live-First Execution:** Lesson scripts support `--print-plan`, `--sql-dry-run`, and live execution with zero fabricated AI outputs; interactive offline browsing lives solely in the visibly badged `OFFLINE PREVIEW` mode of [Showcase Studio](../studio/README.md).
6. **Intuition-First Mathematics:** Operational formulas stay compact and pair with 1–5 line Python or NumPy snippets, linking out to [`learning/00-math-for-ai/concept_index.md`](../../../learning/00-math-for-ai/concept_index.md) for full derivations.

## How to Study Each Chapter

1. Read the opening `Engineering Problem` and `Core Mental Model` sections before launching the corresponding module notebooks in [`00_setup_and_bigquery_ai_compass.ipynb`](../00_setup_and_bigquery_ai_compass.ipynb).
2. Work through `Intuition First` and run the short Python expressions locally to internalize the sizing and cost thresholds.
3. Inspect the companion ADR in [`architectures/`](../architectures/README.md) and quick-reference tables in [`cheatsheets/`](../cheatsheets/README.md) when completing each lesson's `exercise.sql` and `exercise.py`.
4. Test comprehension with the `Review Questions` section before checking the worked answers at the bottom of the chapter.
