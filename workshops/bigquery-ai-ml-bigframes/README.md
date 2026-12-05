# 🚀 BigQuery AI, Machine Learning, Unstructured Data & BigFrames Mastery Workshop

> **Theme:** Cloud-Native, Live-First, Multi-Industry & Multimodal Flagship Workshop on BigQuery AI, BigQuery ML (`TabFM 1.1` & `TimesFM 3.0`), Document Intelligence, Two-Stage RAG (`AI.RANK`), `BigFrames`, Lakehouse MLOps, Cloud DLP -> Regional Model Armor Safety Gates, Public Managed BigQuery MCP & Google ADK 2.x

> ⏱️ **Estimated Time:** 1-Day Executive, 3-Day Intensive, or 5-Day Deep-Dive (`9 Modules / 36 Lessons / 37 Live-Executed Five-Badge Notebooks` + Interactive 5-Tab Studio) | 📊 **Level:** L100 -> L400 Production Engineering | 💰 **Cost:** Free Offline Plan (`--print-plan`) & Free Live SQL Dry-Run (`--sql-dry-run`) / Guarded Live Execution (`maximum_bytes_billed >= 50 MiB`)

**Quick Navigation:** [Compass Setup Notebook (`00_setup_and_bigquery_ai_compass.ipynb`)](./00_setup_and_bigquery_ai_compass.ipynb) · [Instructor Delivery Guide (`INSTRUCTOR_GUIDE.md`)](./INSTRUCTOR_GUIDE.md) · [BigQuery AI Showcase Studio (`studio/`)](./studio/README.md) · [Terraform & Infra (`infra/`)](./infra/README.md) · [Lectures (`lectures/`)](./lectures/README.md) · [Architectures (`architectures/`)](./architectures/README.md) · [Cheatsheets (`cheatsheets/`)](./cheatsheets/README.md) · [Marp Slides (`slides/`)](./slides/README.md) · [Official References (`references/`)](./references/README.md)

## 💡 Why This Matters

Traditionally, applying generative AI, document intelligence, and machine learning to enterprise warehouse data required exporting terabytes of structured tables and unstructured files to external GPU clusters—duplicating storage, breaking IAM governance, and multiplying operational risk. **BigQuery AI, Machine Learning, Unstructured Data & BigFrames Mastery Workshop** brings managed Gemini SQL operators, `ObjectRef` multimodal processing, Document AI parsing and chunking, two-stage vector retrieval with `AI.RANK`, classical BQML alongside `TabFM 1.1` and `TimesFM 3.0`, BigQuery DataFrames (`bigframes`), Cloud DLP -> Regional Model Armor safety gates, and Public Managed BigQuery MCP directly into BigQuery's petabyte-scale engine—eliminating data movement while keeping security and FinOps under standard SQL, Python, and Terraform.

## 🎯 Learning Objectives

By completing this workshop, you will be able to:

1. **Architect Zero-Movement Multimodal AI Systems:** Route workloads cleanly across managed `AI.*` SQL operators (`AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.TRANSLATE`, `AI.COUNT_TOKENS`), GoogleSQL pipe syntax (`|>`), BigLake Object Tables, `ObjectRef` columns, `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`), `AI.CHUNK_DOCUMENT`, and persistent dataset-scoped `LANGUAGE python` UDFs.
2. **Build High-Precision Retrieval & Warehouse ML:** Design autonomous embedding pipelines (`gemini-embedding-2`, `text-embedding-005`), `VECTOR INDEX` (`TREE_AH` / `IVF`) and `AI INDEX` retrieval, hybrid lexical + semantic search with GA `AI.RANK` cross-encoder reranking, leakage-free `CREATE MODEL ... TRANSFORM(...)` baselines, zero-shot `TabFM 1.1` benchmarks, `AI.KEY_DRIVERS` / `AI.CAUSAL_EFFECT`, and `TimesFM 3.0` multivariate covariate forecasting.
3. **Operate Governed Python, MLOps & Agentic BigQuery:** Compile Pandas/Scikit-Learn and multimodal pipelines inside BigQuery with `bigframes==2.54.0` (`from bigframes import BigQueryOptions`, `bbq.obj`, `bbq.ai`), serve point-in-time features, monitor skew/drift (`ML.VALIDATE_DATA_SKEW` / `DRIFT`), enforce **Cloud DLP v2 strictly before Regional Model Armor**, connect Public Managed BigQuery MCP (`execute_sql_readonly`) to a Google ADK `2.15.0` graph `Workflow` capstone, and prove zero-orphan teardown (`remaining_active: 0`).

## 🛠️ Required Resources & Prerequisites

- **Local Client Environment (Python `3.12+` & `uv`):**
  - Install dependencies in the isolated workshop environment: `uv sync --directory workshops/bigquery-ai-ml-bigframes`.
  - Inspect rendered SQL plans offline (`--print-plan`), run the fast offline pytest suite (`< 5.0s`), and explore the visibly badged `OFFLINE PREVIEW` mode of `BigQuery AI Showcase Studio` (`127.0.0.1:8091`) with zero cloud spend.
- **Live Google Cloud Execution (BigQuery Studio, Colab Enterprise, Vertex AI Workbench, or Cloudtop):**
  - A Google Cloud Project (`US` BigQuery location recommended; note `AI.PARSE_DOCUMENT` excludes `europe-west2` and `europe-west6`) provisioned via Org-Policy-compliant Terraform under [`infra/`](./infra/README.md).
  - Required APIs: BigQuery, BigQuery Storage, BigQuery Connection, BigLake, Vertex AI, Document AI, Cloud Storage, Cloud DLP, Model Armor, Dataplex, Cloud Translation/Vision/Speech/NL.
  - Least-privilege roles: `roles/bigquery.jobUser`, `roles/bigquery.dataEditor`, `roles/bigquery.connectionUser`, `roles/storage.objectUser`, `roles/dlp.user`, `roles/modelarmor.user`, `roles/dataplex.viewer`, `roles/mcp.toolUser`, plus connection SA roles (`roles/aiplatform.user`, `roles/documentai.editor` on first run -> `roles/documentai.viewer` steady-state, `roles/cloudtranslate.user`).

## 🏛️ 3-Layer Cloud-Native Workshop Architecture

```mermaid
flowchart TB
    subgraph L0["Layer 0 · Entry & Interactive Showcase"]
        Compass["00_setup_and_bigquery_ai_compass.ipynb · 5-Badge Setup"]
        Studio["BigQuery AI Showcase Studio · 127.0.0.1:8091 · 5 Tabs"]
    end

    subgraph L1["Layer 1 · Reference Hubs & Delivery Guides"]
        Hubs["Lectures · Architecture ADRs · Cheatsheets · Marp Slides · References · Instructor Guide"]
    end

    subgraph L2["Layer 2 · Shared Runtime, Org-Policy IaC & Multi-Industry Fixtures"]
        Runtime["bq_ai_lab Runtime · sql_guard · safety DLP->ModelArmor · pricing · ledger · teardown"]
        IaC["infra/ Terraform & Lifecycle CLIs · data/ Seed SQL & Multimodal Samples"]
    end

    subgraph L3["Layer 3 · 9 Multi-Industry Modules · 36 Lessons · 37 Notebooks"]
        M13["Modules 01-03: GenAI SQL · Unstructured DocAI · Embeddings & AI.RANK RAG"]
        M46["Modules 04-06: BQML & TabFM 1.1 · TimesFM 3.0 & ARIMA · BigFrames 2.54"]
        M79["Modules 07-09: Lakehouse & GraphRAG · MLOps Safety Gates · Managed MCP & ADK 2.x Capstone"]
    end

    L0 --> L1 --> L2 --> L3
```

## 🌟 Pedagogical Architecture: Cloud-Native Lesson Bundle

Every lesson across all **9 Modules (36 Lessons)** lives in a standardized `<NN>_<module>/<NN>.<M>_<lesson>/` directory containing:

1. 📖 **`README.md` (`>= 150` lines):** Starts with `## 💡 Why This Matters`, `## 🎯 Learning Objectives`, and `## 🧠 Intuition First` (operational knobs + concise Python/NumPy expressions + bidirectional `learning/` links), followed by a Mermaid diagram, architecture deep dive, `## 💥 Break-It & Production Guardrails`, execution runbook, and official BigQuery documentation links.
2. 📓 **`demo.ipynb` (5-Badge Live-Executed & Scrubbed Notebook):** Runs cleanly across **Google Colab**, **Colab Enterprise**, **Vertex AI Workbench**, **BigQuery Studio**, and **Local `uv`** with collapsed Apache-2.0 `Cell 0`, compact `dpi=100` visualizations, `.head(10)` preview caps, and scrubbed outputs.
3. 🗄️ **`demo.sql`:** Validated statically and against live BigQuery dry-run (`tools/bq_dry_run.py`) with zero retired models, zero `connection_id => 'DEFAULT'`, and single-`STRUCT` `AI.IF` / `AI.SCORE` syntax.
4. 🐍 **`demo.py` (Cloud-Native Live-First Runner):** Supports `--print-plan` (offline SQL render), `--sql-dry-run` (free live BigQuery byte/cost estimate), and default live execution guarded by `maximum_bytes_billed >= 50 MiB` (`demo_` DDL namespace, zero hardcoded fake AI outputs).
5. 🛠️ **`exercise.{sql,py}` & `solution.{sql,py}`:** Guided challenge stubs (`NotImplementedError` on incomplete Python functions) paired with verified reference solutions (`solution_` DDL namespace), plus the 100-point anti-cheater grader [`grade.py`](./09_agentic_bigquery_mcp_and_capstone/09.3_capstone_multimodal_enterprise_intelligence_agent/grade.py) in Capstone `09.3`.

## ⚡ Quickstart: Live-First CLI, Infra Bootstrap & Showcase Studio (`127.0.0.1:8091`)

```bash
# 1. Sync the dedicated Python 3.12 virtual environment
uv sync --directory workshops/bigquery-ai-ml-bigframes

# 2. Run the fast (<5s) offline unit & contract test suite
PYTHONDONTWRITEBYTECODE=1 workshops/bigquery-ai-ml-bigframes/.venv/bin/pytest workshops/bigquery-ai-ml-bigframes/tests -q

# 3. Preview Terraform & multi-industry fixture bootstrap offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/bootstrap_bigquery_ai.py --dry-run

# 4. Run any lesson in offline plan mode, free live SQL dry-run, or guarded live GCP mode
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/demo.py --print-plan
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/demo.py --sql-dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/demo.py

# 5. Launch the interactive 5-tab BigQuery AI Showcase Studio (loopback 127.0.0.1:8091)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python -m studio.app
# Open http://localhost:8091  |  Health check: curl -s http://127.0.0.1:8091/api/health

# 6. Verify deterministic zero-orphan teardown (final line: remaining_active: 0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python workshops/bigquery-ai-ml-bigframes/infra/teardown_bigquery_ai.py --dry-run
```

## 🗺️ 9-Module, 36-Lesson Multi-Industry Curriculum (`37` Notebooks)

| Module | Industry Vertical | Lessons | Core Capabilities & Companion Hubs |
| :--- | :--- | :---: | :--- |
| **`00` (Root Compass)** | Cross-Industry Setup | `1` | [`00_setup_and_bigquery_ai_compass.ipynb`](./00_setup_and_bigquery_ai_compass.ipynb) · Step-0 ADC pre-flight, billing floor, dataset resolver · [Architecture 00](./architectures/00_gold_standard_workshop_blueprint.md) |
| [**`01_generative_ai_and_managed_sql`**](./01_generative_ai_and_managed_sql/README.md) | Retail & Global E-Commerce | `4` (`01.1`–`01.4`) | Connections, model routing, `AI.GENERATE*`, `AI.IF`/`CLASSIFY`/`SCORE`/`AGG`/`TRANSLATE`, pipe syntax `\|>`, `AI.COUNT_TOKENS`, `MINIMIZE_COST` · [Lecture 01](./lectures/01_generative_ai_and_managed_sql.md) · [ADR 01](./architectures/01_genai_sql_and_model_routing_adr.md) |
| [**`02_unstructured_and_multimodal_processing`**](./02_unstructured_and_multimodal_processing/README.md) | Insurance, Financial Filings & Media | `4` (`02.1`–`02.4`) | Object Tables, `ObjectRef` (`OBJ.*`), GA `AI.PARSE_DOCUMENT` (`layout-v1`/`raw-docai`) & `AI.CHUNK_DOCUMENT`, image SQL transforms, Cloud AI services, persistent `LANGUAGE python` UDFs · [Lecture 02](./lectures/02_unstructured_multimodal_and_document_intelligence.md) · [ADR 02](./architectures/02_unstructured_objectref_and_docai_adr.md) |
| [**`03_embeddings_vector_search_and_rag`**](./03_embeddings_vector_search_and_rag/README.md) | Capital Markets & Equity Research | `5` (`03.1`–`03.5`) | `gemini-embedding-2` & `text-embedding-005`, autonomous embeddings, `CREATE AI INDEX` vs. `VECTOR INDEX` (`IVF`/`TREE_AH`), lexical `SEARCH INDEX`, hybrid `VECTOR_SEARCH`, GA `AI.RANK`, end-to-end multimodal PDF RAG · [Lecture 03](./lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [ADR 03](./architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) |
| [**`04_bigquery_ml_and_foundation_models`**](./04_bigquery_ml_and_foundation_models/README.md) | FinTech, Healthcare & Digital Media | `5` (`04.1`–`04.5`) | Classical BQML `TRANSFORM(...)`, `BOOSTED_TREE`/`DNN`/`AUTOML` + HPT, zero-shot `TabFM 1.1` (`AI.PREDICT`), XAI/`AI.KEY_DRIVERS`/`AI.CAUSAL_EFFECT`, `KMEANS`/`PCA`/`AUTOENCODER`/`MATRIX_FACTORIZATION` & ONNX/PyTorch/Sklearn import · [Lecture 04](./lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](./architectures/04_bqml_transform_and_tabfm_adr.md) |
| [**`05_time_series_forecasting_and_anomalies`**](./05_time_series_forecasting_and_anomalies/README.md) | Supply Chain, Demand & Energy IoT | `4` (`05.1`–`05.4`) | Zero-shot `TimesFM 2.5` & `AI.DETECT_ANOMALIES`, `TimesFM 3.0` multivariate covariates, parametric `ARIMA_PLUS` / `ARIMA_PLUS_XREG` & hierarchical forecasting, `ML.EXPLAIN_FORECAST` & `ML.DETECT_CHANGE_POINTS` · [Lecture 05](./lectures/05_time_series_timesfm3_and_anomaly_detection.md) · [ADR 05](./architectures/05_timesfm3_multivariate_and_arima_adr.md) |
| [**`06_bigquery_dataframes_bigframes`**](./06_bigquery_dataframes_bigframes/README.md) | Telecom & Urban Mobility | `4` (`06.1`–`06.4`) | `bigframes==2.54.0` `BigQueryOptions`, `ordering_mode="partial"`, `bbq` pushdowns, `@udf`/`@remote_function`, dbt Python, `bigframes.ml` + `to_gbq()`, `bbq.obj` + `bbq.ai` + `bigframes.ml.llm` multimodal pipelines · [Lecture 06](./lectures/06_bigquery_dataframes_bigframes_python.md) · [ADR 06](./architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) |
| [**`07_notebooks_lakehouse_and_graph_bridges`**](./07_notebooks_lakehouse_and_graph_bridges/README.md) | Logistics, Geospatial & Fraud Graphs | `3` (`07.1`–`07.3`) | Colab Enterprise, Data Science Agent & Data Apps, BigLake tables, Storage Read/Write API, Data Transfers, Apache Spark Stored Procedures, and Cross-Engine + GraphRAG bridge · [Lecture 07](./lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) · [ADR 07](./architectures/07_biglake_spark_procedures_and_graphrag_adr.md) |
| [**`08_mlops_governance_and_safety_gates`**](./08_mlops_governance_and_safety_gates/README.md) | Regulated Banking & Platform Eng | `4` (`08.1`–`08.4`) | `ML.FEATURES_AT_TIME` & `FeatureOnlineStore`, Vertex AI Model Registry (`MODEL_REGISTRY='VERTEX_AI'`), `ML.VALIDATE_DATA_SKEW`/`DRIFT`/TFDV, **Cloud DLP v2 BEFORE Regional Model Armor**, and CT orchestration · [Lecture 08](./lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) · [ADR 08](./architectures/08_mlops_dlp_before_model_armor_adr.md) |
| [**`09_agentic_bigquery_mcp_and_capstone`**](./09_agentic_bigquery_mcp_and_capstone/README.md) | Cross-Industry Capstone | `3` (`09.1`–`09.3`) | Conversational Analytics, Data Agents, Data Prep/Canvas/Insights, Public Managed BigQuery / Migration / Data Transfer MCP, Agent Skills, `BigQueryAgentAnalyticsPlugin`, and ADK `2.15.0` `Workflow` capstone (`+ grade.py`) · [Lecture 09](./lectures/09_agentic_bigquery_mcp_skills_and_capstone.md) · [ADR 09](./architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) |

### Complete 36-Lesson Directory Index

| Lesson | Module Directory | Lesson Bundle | Key BigQuery AI / ML Capabilities |
| :---: | :--- | :--- | :--- |
| **`01.1`** | `01_generative_ai_and_managed_sql` | [`01.1_connections_remote_models_and_model_routing`](./01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/README.md) | Default end-user auth, Cloud resource connections, remote models, canonical routing |
| **`01.2`** | `01_generative_ai_and_managed_sql` | [`01.2_ai_generate_and_structured_outputs`](./01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/README.md) | `AI.GENERATE` (`output_schema`), `AI.GENERATE_TABLE`, `AI.GENERATE_BOOL`/`INT`/`DOUBLE` |
| **`01.3`** | `01_generative_ai_and_managed_sql` | [`01.3_managed_ai_operators_and_pipe_syntax`](./01_generative_ai_and_managed_sql/01.3_managed_ai_operators_and_pipe_syntax/README.md) | Single-`STRUCT` `AI.IF`/`SCORE`, `AI.CLASSIFY`, `AI.AGG`, GA `AI.TRANSLATE`, pipe `\|>` |
| **`01.4`** | `01_generative_ai_and_managed_sql` | [`01.4_token_budgeting_distillation_and_ai_finops`](./01_generative_ai_and_managed_sql/01.4_token_budgeting_distillation_and_ai_finops/README.md) | `AI.COUNT_TOKENS`, `optimization_mode => 'MINIMIZE_COST'`, scan-cap FinOps |
| **`02.1`** | `02_unstructured_and_multimodal_processing` | [`02.1_object_tables_and_objectref_multimodal_tables`](./02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/README.md) | BigLake Object Tables, `ObjectRef` columns, `OBJ.MAKE_REF`/`FETCH_METADATA`/`GET_ACCESS_URL`/`GET_READ_URL` |
| **`02.2`** | `02_unstructured_and_multimodal_processing` | [`02.2_document_intelligence_parse_and_chunk`](./02_unstructured_and_multimodal_processing/02.2_document_intelligence_parse_and_chunk/README.md) | GA `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`), GA `AI.CHUNK_DOCUMENT`, `ML.PROCESS_DOCUMENT` |
| **`02.3`** | `02_unstructured_and_multimodal_processing` | [`02.3_multimodal_gemini_and_image_sql_transforms`](./02_unstructured_and_multimodal_processing/02.3_multimodal_gemini_and_image_sql_transforms/README.md) | Multimodal `AI.GENERATE`, `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, color-space/type transforms |
| **`02.4`** | `02_unstructured_and_multimodal_processing` | [`02.4_cloud_ai_services_python_udfs_and_remote_fns`](./02_unstructured_and_multimodal_processing/02.4_cloud_ai_services_python_udfs_and_remote_fns/README.md) | `ML.ANNOTATE_IMAGE`, `ML.TRANSCRIBE`, `ML.TRANSLATE`, persistent `LANGUAGE python` UDFs, Remote Functions |
| **`03.1`** | `03_embeddings_vector_search_and_rag` | [`03.1_text_multimodal_and_open_embeddings`](./03_embeddings_vector_search_and_rag/03.1_text_multimodal_and_open_embeddings/README.md) | `AI.EMBED`, `AI.GENERATE_EMBEDDING`, `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001` |
| **`03.2`** | `03_embeddings_vector_search_and_rag` | [`03.2_autonomous_embeddings_and_ai_indexes`](./03_embeddings_vector_search_and_rag/03.2_autonomous_embeddings_and_ai_indexes/README.md) | `GENERATED ALWAYS AS (AI.EMBED(...))`, `CREATE AI INDEX`, `INFORMATION_SCHEMA.AI_INDEXES`, `AI.SIMILARITY` |
| **`03.3`** | `03_embeddings_vector_search_and_rag` | [`03.3_vector_indexes_and_lexical_search_indexes`](./03_embeddings_vector_search_and_rag/03.3_vector_indexes_and_lexical_search_indexes/README.md) | `CREATE VECTOR INDEX` (`IVF` / `TREE_AH` + `STORING`), `CREATE SEARCH INDEX`, `SEARCH`, `TEXT_ANALYZE` |
| **`03.4`** | `03_embeddings_vector_search_and_rag` | [`03.4_vector_search_hybrid_ai_search_and_ai_rank`](./03_embeddings_vector_search_and_rag/03.4_vector_search_hybrid_ai_search_and_ai_rank/README.md) | Hybrid `VECTOR_SEARCH`, `AI.SEARCH`, GA `AI.RANK` (`top-50` -> `top-5`) |
| **`03.5`** | `03_embeddings_vector_search_and_rag` | [`03.5_end_to_end_multimodal_pdf_rag_pipeline`](./03_embeddings_vector_search_and_rag/03.5_end_to_end_multimodal_pdf_rag_pipeline/README.md) | Full multimodal SEC filing PDF + chart RAG (`parse` -> `chunk` -> `embed` -> `VECTOR_SEARCH` -> `AI.RANK` -> `AI.GENERATE`) |
| **`04.1`** | `04_bigquery_ml_and_foundation_models` | [`04.1_bqml_foundations_and_transform_pipelines`](./04_bigquery_ml_and_foundation_models/04.1_bqml_foundations_and_transform_pipelines/README.md) | `ML.DESCRIBE_DATA`, `LINEAR_REG`/`LOGISTIC_REG`, leakage-free `TRANSFORM(...)`, `ML.EVALUATE` |
| **`04.2`** | `04_bigquery_ml_and_foundation_models` | [`04.2_tree_ensembles_dnn_automl_and_hpt`](./04_bigquery_ml_and_foundation_models/04.2_tree_ensembles_dnn_automl_and_hpt/README.md) | `BOOSTED_TREE_*`, `RANDOM_FOREST_*`, `DNN_*`, `WIDE_AND_DEEP`, `AUTOML_*`, Vizier `NUM_TRIALS` HPT |
| **`04.3`** | `04_bigquery_ml_and_foundation_models` | [`04.3_zero_shot_tabfm_and_supervised_benchmarks`](./04_bigquery_ml_and_foundation_models/04.3_zero_shot_tabfm_and_supervised_benchmarks/README.md) | Zero-shot `TabFM 1.1` (`AI.PREDICT`/`AI.EVALUATE`, `<= 128` cols / `<= 80k` rows) vs. Boosted Tree benchmark |
| **`04.4`** | `04_bigquery_ml_and_foundation_models` | [`04.4_xai_key_drivers_contribution_and_causal_effect`](./04_bigquery_ml_and_foundation_models/04.4_xai_key_drivers_contribution_and_causal_effect/README.md) | `ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`, `AI.KEY_DRIVERS` (`interest_label_col`), `CONTRIBUTION_ANALYSIS`, `AI.CAUSAL_EFFECT` (`intervention_timestamp`) |
| **`04.5`** | `04_bigquery_ml_and_foundation_models` | [`04.5_unsupervised_recsys_and_model_import`](./04_bigquery_ml_and_foundation_models/04.5_unsupervised_recsys_and_model_import/README.md) | `KMEANS`, `PCA`, `AUTOENCODER`, `MATRIX_FACTORIZATION`, ONNX / TensorFlow / XGBoost import |
| **`05.1`** | `05_time_series_forecasting_and_anomalies` | [`05.1_timesfm_univariate_and_anomaly_detection`](./05_time_series_forecasting_and_anomalies/05.1_timesfm_univariate_and_anomaly_detection/README.md) | Zero-shot `TimesFM 2.5` (`AI.FORECAST`), chronological `AI.EVALUATE`, `AI.DETECT_ANOMALIES` |
| **`05.2`** | `05_time_series_forecasting_and_anomalies` | [`05.2_timesfm_3_multivariate_forecasting`](./05_time_series_forecasting_and_anomalies/05.2_timesfm_3_multivariate_forecasting/README.md) | `TimesFM 3.0` multi-target & past/future covariate forecasting across energy grid substations |
| **`05.3`** | `05_time_series_forecasting_and_anomalies` | [`05.3_arima_plus_xreg_and_hierarchical_forecasting`](./05_time_series_forecasting_and_anomalies/05.3_arima_plus_xreg_and_hierarchical_forecasting/README.md) | `ARIMA_PLUS`, `ARIMA_PLUS_XREG`, `holiday_region`, hierarchical reconciliation & bounds |
| **`05.4`** | `05_time_series_forecasting_and_anomalies` | [`05.4_decomposition_change_points_and_ml_anomalies`](./05_time_series_forecasting_and_anomalies/05.4_decomposition_change_points_and_ml_anomalies/README.md) | `ML.EXPLAIN_FORECAST`, `ML.TREND`, `ML.SEASONALITY`, GA `ML.DETECT_CHANGE_POINTS`, `ML.DETECT_ANOMALIES` |
| **`06.1`** | `06_bigquery_dataframes_bigframes` | [`06.1_bigframes_sessions_partial_ordering_and_io`](./06_bigquery_dataframes_bigframes/06.1_bigframes_sessions_partial_ordering_and_io/README.md) | `from bigframes import BigQueryOptions`, `ordering_mode="partial"`, `repr_mode="deferred"`, `.peek()` |
| **`06.2`** | `06_bigquery_dataframes_bigframes` | [`06.2_transformations_bbq_udfs_viz_and_dbt`](./06_bigquery_dataframes_bigframes/06.2_transformations_bbq_udfs_viz_and_dbt/README.md) | `bigframes.bigquery as bbq`, `@bpd.udf`, `@bpd.remote_function`, server-side plotting & dbt Python |
| **`06.3`** | `06_bigquery_dataframes_bigframes` | [`06.3_bigframes_ml_pipelines_and_registry`](./06_bigquery_dataframes_bigframes/06.3_bigframes_ml_pipelines_and_registry/README.md) | `bigframes.ml` `Pipeline` / `ColumnTransformer` / `XGBClassifier`, `to_gbq()`, `read_gbq_model()` |
| **`06.4`** | `06_bigquery_dataframes_bigframes` | [`06.4_bigframes_ai_multimodal_and_llm_pipelines`](./06_bigquery_dataframes_bigframes/06.4_bigframes_ai_multimodal_and_llm_pipelines/README.md) | `bbq.obj`, `bbq.ai`, `GeminiTextGenerator`, `MultimodalEmbeddingGenerator` over tower inspection assets |
| **`07.1`** | `07_notebooks_lakehouse_and_graph_bridges` | [`07.1_colab_enterprise_data_science_agent_and_apps`](./07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/README.md) | BigQuery Studio notebooks, orchestration, Colab Data Science Agent, geospatial viz & Data Apps |
| **`07.2`** | `07_notebooks_lakehouse_and_graph_bridges` | [`07.2_biglake_storage_api_transfers_and_spark_procs`](./07_notebooks_lakehouse_and_graph_bridges/07.2_biglake_storage_api_transfers_and_spark_procs/README.md) | BigLake GCS tables, Storage Read/Write API, Data Transfers, `TABLE_STORAGE*`, Spark Stored Procedures |
| **`07.3`** | `07_notebooks_lakehouse_and_graph_bridges` | [`07.3_cross_engine_and_graphrag_bridge`](./07_notebooks_lakehouse_and_graph_bridges/07.3_cross_engine_and_graphrag_bridge/README.md) | BigQuery AI vs. Managed Spark 4.x decision rules & BigQuery GraphRAG (`graph-search`) bridge |
| **`08.1`** | `08_mlops_governance_and_safety_gates` | [`08.1_point_in_time_features_and_online_serving`](./08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/README.md) | `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, `TRANSFORM_ONLY`, RLS, Vertex `FeatureOnlineStore` |
| **`08.2`** | `08_mlops_governance_and_safety_gates` | [`08.2_vertex_model_registry_aliases_and_export`](./08_mlops_governance_and_safety_gates/08.2_vertex_model_registry_aliases_and_export/README.md) | `MODEL_REGISTRY='VERTEX_AI'`, version aliases, `EXPORT MODEL`, `v2/models` REST lifecycle |
| **`08.3`** | `08_mlops_governance_and_safety_gates` | [`08.3_skew_drift_tfdv_and_ai_index_monitoring`](./08_mlops_governance_and_safety_gates/08.3_skew_drift_tfdv_and_ai_index_monitoring/README.md) | `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_*`, Vector/AI Index coverage & audit logs |
| **`08.4`** | `08_mlops_governance_and_safety_gates` | [`08.4_dlp_model_armor_safety_gates_and_ct_orchestration`](./08_mlops_governance_and_safety_gates/08.4_dlp_model_armor_safety_gates_and_ct_orchestration/README.md) | **Cloud DLP v2 BEFORE Regional Model Armor**, Knowledge Catalog governance & CT pipelines |
| **`09.1`** | `09_agentic_bigquery_mcp_and_capstone` | [`09.1_conversational_analytics_data_agents_and_studio_ai`](./09_agentic_bigquery_mcp_and_capstone/09.1_conversational_analytics_data_agents_and_studio_ai/README.md) | Conversational Analytics, Data Agents, Data Engineering Agent, Data Prep, Data Canvas & Data Insights |
| **`09.2`** | `09_agentic_bigquery_mcp_and_capstone` | [`09.2_managed_bigquery_mcp_agent_skills_and_analytics`](./09_agentic_bigquery_mcp_and_capstone/09.2_managed_bigquery_mcp_agent_skills_and_analytics/README.md) | Public Managed BigQuery / Migration / Data Transfer MCP, Agent Skills & `BigQueryAgentAnalyticsPlugin` |
| **`09.3`** | `09_agentic_bigquery_mcp_and_capstone` | [`09.3_capstone_multimodal_enterprise_intelligence_agent`](./09_agentic_bigquery_mcp_and_capstone/09.3_capstone_multimodal_enterprise_intelligence_agent/README.md) | End-to-end ADK `2.15.0` graph `Workflow` multimodal intelligence capstone + 100-pt anti-cheater `grade.py` |

## 📐 Math Intuition Map & Cross-Workshop Companion Bridges

Operational formulas in every lesson start with plain-English intuition and concise Python/NumPy expressions, while multi-step derivations live in [`learning/00-math-for-ai/`](../../learning/00-math-for-ai/README.md) and the bidirectional [**Math Concept Index (`concept_index.md`)**](../../learning/00-math-for-ai/concept_index.md):

- **Core Primers:** [Calculus (`00/02`)](../../learning/00-math-for-ai/02_calculus_for_learning.ipynb) · [Probability & Information (`00/03`)](../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Statistics for Evaluation (`00/04`)](../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Linear Algebra for Embeddings (`00/05`)](../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Vectorized vs. Row-Based (`00/07`)](../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed Aggregation (`00/09`)](../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)
- **Companion Workshops & Demos:** [Apache Spark ML & Open Lakehouse (`workshops/apache-spark-ml/`)](../apache-spark-ml/README.md) · [BigQuery GraphRAG (`workshops/bigquery-graph/`)](../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/README.md) · [Agent Platform MLOps (`workshops/agent-platform-mlops/`)](../agent-platform-mlops/README.md) · [Google Cloud Model Armor (`workshops/model-armor/`)](../model-armor/README.md) · [Unstructured Data Insights Demo (`demos/da-unstructured-insights/`)](../../demos/da-unstructured-insights/README.md)

## Verify This Workshop

Run the unified 6-gate verification suite from the repository root:

```bash
python3 tools/verify_workshop.py bigquery-ai-ml-bigframes --strict-docs
```

## License & Public Dataset Attribution

- **Source Code, Notebooks & Curriculum License:** Licensed under the **Apache License, Version 2.0 (`Apache-2.0`)**.
  Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
- **Public Dataset Attributions:**
  - **BigQuery Public Datasets (`bigquery-public-data.thelook_ecommerce`, `bigquery-public-data.bbc_news`, `bigquery-public-data.iowa_liquor_sales`, `bigquery-public-data.new_york_citibike`):** Hosted by Google Cloud Public Datasets under their respective public dataset terms; queries always bill the caller's Google Cloud project.
  - **Google Cloud Public Sample Corpora (`gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/`, `gs://cloud-samples-data/documentai/SampleDocuments/`):** Official read-only Google Cloud documentation sample assets used alongside deterministic local workshop fixtures generated under `data/multimodal_samples/`.
