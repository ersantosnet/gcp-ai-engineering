# 🚀 BigQuery AI, BQML, Vector Search & BigFrames Mastery Workshop


> ⏱️ **Estimated Time:** 90–120 mins (Module) | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **BigQuery AI, BQML, Vector Search & BigFrames Mastery Workshop** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **BigQuery AI, BQML, Vector Search & BigFrames Mastery Workshop**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **BigQuery AI, BQML, Vector Search & BigFrames Mastery Workshop**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

Welcome to the **Definitive BigQuery AI, Machine Learning (BQML), Vector Search, and BigFrames Engineering Workshop** (`workshops/bigquery-ai-ml-bigframes/`)!

This curriculum is **100% grounded** in the **193 official Google Cloud BigQuery documentation pages** (**Theme:** `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`).

---

## 🌟 Pedagogical Architecture: The 5-File Sub-Module Bundle

Every single lesson across all **6 Modules (26 Sub-Modules)** is self-contained in its own directory and includes **5 engineering deliverables** (plus the 1-click root setup notebook [`00_setup_workshop_environment.ipynb`](./00_setup_workshop_environment.ipynb)):

1. 📓 **`demo.ipynb` (Unified Interactive BigQuery Studio / Colab Enterprise Notebook)**:
   - Cloud-native Jupyter Notebook designed to upload directly into **BigQuery Studio (`Upload to Colab Enterprise`)** or open in VS Code / Vertex AI Workbench.
   - Combines the architectural lecture walkthrough, multi-step **`%%bigquery <df_var>`** SQL magic cells, native **`bigframes.pandas` / `bigframes.ml`** code cells, DataFrame/Matplotlib visualization cells, and a dedicated **Hands-On Exercise (`TODO`) + Complete Reference Solution** section at the bottom.
2. 📖 **`README.md` (Deep Technical Lecture & Documentation Index)**:
   - Architectural deep dive explaining how BigQuery executes the operation under the hood (distributed storage pushdown, Vertex AI remote RPC batching, ScaNN/IVF vector indexing, or BigFrames SQL compilation).
   - Visual **Mermaid architecture & data-flow diagrams**.
   - Production best practices, syntax constraints (`FROM` clause TVFs, `=>` named arguments, `ordering_mode="partial"`), and cost/slot governance checklists.
   - **`## Official BigQuery Documentation References`** table with direct clickable links to the underlying `https://docs.cloud.google.com/bigquery/docs/...` documentation pages.
3. 🗄️ **`demo.sql` (Annotated GoogleSQL Live Demo)**:
   - Production-ready BigQuery SQL script using **BigQuery Public Datasets** (`bigquery-public-data.thelook_ecommerce`, `bigquery-public-data.bbc_news`, `bigquery-public-data.iowa_liquor_sales`) and the workshop schema (`bq_ai_workshop`).
4. 🐍 **`demo.py` (Executable Python / BigFrames Runner with Offline Dry-Run Mode)**:
   - Runnable immediately on Cloudtop (`python3 demo.py --dry-run`) to validate SQL AST patterns, schema transformations, and sample outputs offline, or with `--live --project <PROJECT_ID>` to execute against a live Google Cloud project.
5. 🛠️ **`exercise.sql` & `solution.sql` (plus `.py` for BigFrames Modules)**:
   - Hands-on engineering challenge with guided `TODO` prompts, verification criteria, and a complete production reference solution.

```mermaid
flowchart TD
    subgraph M1["Module 01: Generative AI & Managed LLM SQL"]
        L1["01.1 Remote Models & Connections<br/>01.2 AI.GENERATE & AI.GENERATE_TABLE<br/>01.3 AI.IF, AI.CLASSIFY, AI.SCORE, AI.AGG<br/>01.4 Object Tables & Multimodal Inference<br/>01.5 AI.COUNT_TOKENS & Cost Governance"]
    end

    subgraph M2["Module 02: Vector Search, Embeddings & RAG"]
        L2["02.1 AI.EMBED & AI.GENERATE_EMBEDDING<br/>02.2 Autonomous Embeddings & AI.SIMILARITY<br/>02.3 CREATE VECTOR INDEX (IVF vs TREE_AH)<br/>02.4 VECTOR_SEARCH & Hybrid AI.SEARCH<br/>02.5 End-to-End Enterprise PDF RAG"]
    end

    subgraph M3["Module 03: BigQuery ML (BQML) & Explainability"]
        L3["03.1 CREATE MODEL & TRANSFORM Pipelines<br/>03.2 Boosted Trees, DNN & Hyperparameter Tuning<br/>03.3 XAI (EXPLAIN_PREDICT), AI.KEY_DRIVERS & Contribution Analysis<br/>03.4 Unsupervised (KMeans, PCA, Autoencoder) & RecSys<br/>03.5 ONNX/PyTorch/Sklearn Import & Vertex AI MLOps"]
    end

    subgraph M4["Module 04: Time-Series Forecasting & Anomalies"]
        L4["04.1 Zero-Shot TimesFM 2.5 (AI.FORECAST & AI.EVALUATE)<br/>04.2 Parametric ARIMA_PLUS & ARIMA_PLUS_XREG<br/>04.3 Multi-Series Hierarchical & Holiday Forecasting<br/>04.4 ML.EXPLAIN_FORECAST & Anomaly Detection"]
    end

    subgraph M5["Module 05: BigQuery DataFrames (BigFrames Python)"]
        L5["05.1 Sessions, Partial Ordering & Lazy Evaluation<br/>05.2 Data Manipulation, bbq Pushdowns & @remote_function<br/>05.3 bigframes.ml Pipelines & Model Persistence<br/>05.4 bigframes.ml.llm (GeminiTextGenerator)"]
    end

    subgraph M6["Module 06: Colab Enterprise, BigLake & Apache Spark"]
        L6["06.1 Colab Enterprise & Data Science Agent<br/>06.2 BigLake Tables, Storage API & Data Transfers<br/>06.3 Apache Spark Stored Procedures in BigQuery"]
    end

    subgraph M7["Module 07: Lakehouse & Agent Platform MLOps"]
        L7["07.1 ML.FEATURES_AT_TIME, TRANSFORM_ONLY & FeatureOnlineStore<br/>07.2 MODEL_REGISTRY='VERTEX_AI', Aliases & Multi-Model Co-Hosting<br/>07.3 ML.VALIDATE_DATA_SKEW, ML.VALIDATE_DATA_DRIFT & Vector Audits<br/>07.4 Continuous Training (Dataform vs Spark Proc vs KFP v2)"]
    end

    M1 --> M2 --> M3 --> M4 --> M5 --> M6 --> M7
```

---

## 🗺️ Complete 7-Module, 30-Sub-Module Curriculum

### [Module 01: Generative AI & Managed LLM SQL Functions](./01-generative-ai-and-managed-sql-functions/README.md)
| Lesson | Sub-Module Directory | Core BigQuery AI Capabilities |
| :---: | :--- | :--- |
| **01.1** | [`01_genai_overview_and_remote_models`](./01-generative-ai-and-managed-sql-functions/01_genai_overview_and_remote_models/README.md) | Vertex AI `'DEFAULT'` connection, `CREATE MODEL ... REMOTE WITH CONNECTION`, Gemini / Claude / Llama / Open models, IAM roles. |
| **01.2** | [`02_ai_generate_and_structured_outputs`](./01-generative-ai-and-managed-sql-functions/02_ai_generate_and_structured_outputs/README.md) | `AI.GENERATE` (`output_schema`), `AI.GENERATE_TABLE` (TVF), `AI.GENERATE_TEXT`, typed scalars (`AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`). |
| **01.3** | [`03_managed_ai_functions_if_classify_score_agg`](./01-generative-ai-and-managed-sql-functions/03_managed_ai_functions_if_classify_score_agg/README.md) | Managed zero-DDL SQL operators: `WHERE AI.IF((instr, col))`, `GROUP BY AI.CLASSIFY(...)`, `ORDER BY AI.SCORE((rubric, col))`, and `AI.AGG(...)`. |
| **01.4** | [`04_multimodal_object_tables_and_remote_functions`](./01-generative-ai-and-managed-sql-functions/04_multimodal_object_tables_and_remote_functions/README.md) | BigLake Object Tables over GCS (`ObjectRef`), multimodal inference over PDFs/images, Cloud Run `REMOTE FUNCTION`. |
| **01.5** | [`05_token_estimation_cost_control_and_optimization`](./01-generative-ai-and-managed-sql-functions/05_token_estimation_cost_control_and_optimization/README.md) | Pre-flight token auditing with `AI.COUNT_TOKENS`, query optimization, batch sizing, and Vertex AI quota governance. |

### [Module 02: Vector Search, Embeddings & Enterprise RAG](./02-vector-search-embeddings-and-rag/README.md)
| Lesson | Sub-Module Directory | Core Vector & RAG Capabilities |
| :---: | :--- | :--- |
| **02.1** | [`01_text_and_multimodal_embeddings`](./02-vector-search-embeddings-and-rag/01_text_and_multimodal_embeddings/README.md) | Scalar `AI.EMBED`, table-valued `AI.GENERATE_EMBEDDING` & `ML.GENERATE_EMBEDDING` (`text-embedding-005`, multimodal, ONNX/TF). |
| **02.2** | [`02_autonomous_embedding_generation_and_similarity`](./02-vector-search-embeddings-and-rag/02_autonomous_embedding_generation_and_similarity/README.md) | `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` and zero-index `AI.SIMILARITY`. |
| **02.3** | [`03_vector_indexes_ivf_tree_ah_and_governance`](./02-vector-search-embeddings-and-rag/03_vector_indexes_ivf_tree_ah_and_governance/README.md) | `CREATE VECTOR INDEX` (`IVF` vs `TREE_AH`), `STORING()` payload columns, `lexical_search_columns`, `INFORMATION_SCHEMA.VECTOR_INDEXES`. |
| **02.4** | [`04_vector_search_and_hybrid_ai_search`](./02-vector-search-embeddings-and-rag/04_vector_search_and_hybrid_ai_search/README.md) | `VECTOR_SEARCH` (`top_k`, `fraction_lists_to_search`, `use_brute_force`) and `AI.SEARCH` (`mode => 'AUTO' / 'VECTOR' / 'HYBRID'`). |
| **02.5** | [`05_end_to_end_enterprise_rag_pipeline`](./02-vector-search-embeddings-and-rag/05_end_to_end_enterprise_rag_pipeline/README.md) | End-to-end SQL RAG pipeline combining PDF Object Tables, chunking, `VECTOR_SEARCH` retrieval, and grounded `AI.GENERATE` answers. |

### [Module 03: BigQuery ML (BQML) Tabular Modeling, XAI & Vertex MLOps](./03-bigquery-ml-tabular-and-explainability/README.md)
| Lesson | Sub-Module Directory | Core BQML & MLOps Capabilities |
| :---: | :--- | :--- |
| **03.1** | [`01_bqml_foundations_and_transform_pipelines`](./03-bigquery-ml-tabular-and-explainability/01_bqml_foundations_and_transform_pipelines/README.md) | `ML.DESCRIBE_DATA`, `CREATE MODEL`, leakage-free preprocessing via `TRANSFORM(...)` (`ML.STANDARD_SCALER`, `ML.QUANTILE_BUCKETIZE`), `ML.TRANSFORM`. |
| **03.2** | [`02_tree_ensembles_dnn_and_hyperparameter_tuning`](./03-bigquery-ml-tabular-and-explainability/02_tree_ensembles_dnn_and_hyperparameter_tuning/README.md) | `BOOSTED_TREE_*`, `RANDOM_FOREST_*`, `DNN_*`, `WIDE_AND_DEEP`, automated `NUM_TRIALS` hyperparameter tuning, `ML.EVALUATE`. |
| **03.3** | [`03_explainable_ai_and_contribution_analysis`](./03-bigquery-ml-tabular-and-explainability/03_explainable_ai_and_contribution_analysis/README.md) | `ML.EXPLAIN_PREDICT`, global feature importance, `AI.KEY_DRIVERS` TVF, and `CONTRIBUTION_ANALYSIS` (`ML.GET_INSIGHTS`). |
| **03.4** | [`04_unsupervised_learning_and_recommenders`](./03-bigquery-ml-tabular-and-explainability/04_unsupervised_learning_and_recommenders/README.md) | `KMEANS` segmentation, `PCA` projection, `AUTOENCODER` anomaly scoring, `MATRIX_FACTORIZATION` recommendations, `AI.PREDICT`. |
| **03.5** | [`05_onnx_pytorch_sklearn_import_and_vertex_mlops`](./03-bigquery-ml-tabular-and-explainability/05_onnx_pytorch_sklearn_import_and_vertex_mlops/README.md) | Importing Scikit-Learn/PyTorch `ONNX` and TensorFlow models (`ResNet`/`MobileNet`), GCS model export, Vertex AI Model Registry & monitoring. |

### [Module 04: Time-Series Forecasting & Anomaly Detection](./04-time-series-forecasting-and-anomalies/README.md)
| Lesson | Sub-Module Directory | Core Time-Series Capabilities |
| :---: | :--- | :--- |
| **04.1** | [`01_zero_shot_timesfm_ai_forecast_and_evaluate`](./04-time-series-forecasting-and-anomalies/01_zero_shot_timesfm_ai_forecast_and_evaluate/README.md) | Zero-shot foundation forecasting with **TimesFM 2.5** (`AI.FORECAST`), chronological splits, `AI.EVALUATE`, and `AI.DETECT_ANOMALIES`. |
| **04.2** | [`02_arima_plus_and_external_regressors_xreg`](./04-time-series-forecasting-and-anomalies/02_arima_plus_and_external_regressors_xreg/README.md) | `ARIMA_PLUS` & `ARIMA_PLUS_XREG` with promotional regressors, `ML.ARIMA_EVALUATE`, `ML.FORECAST`, and `forecast_limit_lower_bound`. |
| **04.3** | [`03_multi_series_hierarchical_and_holiday_forecasting`](./04-time-series-forecasting-and-anomalies/03_multi_series_hierarchical_and_holiday_forecasting/README.md) | Forecasting thousands of series (`time_series_id_col`), hierarchical bottom-up reconciliation (`hierarchical_time_series`), `holiday_region`. |
| **04.4** | [`04_explain_forecast_and_time_series_anomalies`](./04-time-series-forecasting-and-anomalies/04_explain_forecast_and_time_series_anomalies/README.md) | Decomposing trend, seasonality, holiday effects, and step changes via `ML.EXPLAIN_FORECAST` and `ML.DETECT_ANOMALIES`. |

### [Module 05: BigQuery DataFrames (`bigframes`) Python Data & ML](./05-bigquery-dataframes-bigframes-python/README.md)
| Lesson | Sub-Module Directory | Core BigFrames Capabilities |
| :---: | :--- | :--- |
| **05.1** | [`01_bigframes_architecture_sessions_and_ordering`](./05-bigquery-dataframes-bigframes-python/01_bigframes_architecture_sessions_and_ordering/README.md) | `import bigframes.pandas as bpd`, `BigQueryOptions`, `ordering_mode="partial"`, `repr_mode="deferred"`, `peek()` vs `.to_pandas()`. |
| **05.2** | [`02_data_manipulation_bbq_sql_and_remote_functions`](./05-bigquery-dataframes-bigframes-python/02_data_manipulation_bbq_sql_and_remote_functions/README.md) | Vectorized `str`/`dt` accessors, `bigframes.bigquery as bbq` (`array_agg`, `struct`), `@bpd.remote_function`, server-side plotting & dbt. |
| **05.3** | [`03_bigframes_ml_pipelines_and_persistence`](./05-bigquery-dataframes-bigframes-python/03_bigframes_ml_pipelines_and_persistence/README.md) | `bigframes.ml` (`LinearRegression`, `LogisticRegression`, `KMeans`, `PCA.predict()`, `ARIMAPlus`), `model.to_gbq()`, `bpd.read_gbq_model()`. |
| **05.4** | [`04_bigframes_llm_and_gemini_integration`](./05-bigquery-dataframes-bigframes-python/04_bigframes_llm_and_gemini_integration/README.md) | Python LLM orchestration using `bigframes.ml.llm.GeminiTextGenerator`, batch prompt transformations, and hybrid ML+GenAI pipelines. |

### [Module 06: Colab Enterprise Notebooks, BigLake & Apache Spark Procedures](./06-notebooks-biglake-and-spark-procedures/README.md)
| Lesson | Sub-Module Directory | Core Lakehouse & Compute Capabilities |
| :---: | :--- | :--- |
| **06.1** | [`01_colab_enterprise_notebooks_and_data_science_agent`](./06-notebooks-biglake-and-spark-procedures/01_colab_enterprise_notebooks_and_data_science_agent/README.md) | Creating, managing, and scheduling BigQuery Studio notebooks, autonomous workflows with the **Colab Data Science Agent**, data apps. |
| **06.2** | [`02_biglake_tables_storage_api_and_data_transfers`](./06-notebooks-biglake-and-spark-procedures/02_biglake_tables_storage_api_and_data_transfers/README.md) | BigLake external tables over GCS (`Parquet`/`Avro`/`ORC`/`CSV`/`JSON`), BigQuery Storage Read/Write API, `INFORMATION_SCHEMA.TABLE_STORAGE*`, Data Transfers. |
| **06.3** | [`03_apache_spark_stored_procedures_in_bigquery`](./06-notebooks-biglake-and-spark-procedures/03_apache_spark_stored_procedures_in_bigquery/README.md) | Authoring and invoking serverless PySpark Stored Procedures (`CREATE PROCEDURE ... OPTIONS(engine='SPARK')`) inside BigQuery. |

### [Module 07: Lakehouse & Agent Platform MLOps — Feature Serving, Registry, Skew/Drift Monitoring & Continuous Orchestration](./07-mlops-feature-serving-monitoring-and-orchestration/README.md)
| Lesson | Sub-Module Directory | Core Lakehouse & Agent Platform MLOps Capabilities |
| :---: | :--- | :--- |
| **07.1** | [`01_point_in_time_features_transform_only_and_online_store`](./07-mlops-feature-serving-monitoring-and-orchestration/01_point_in_time_features_transform_only_and_online_store/README.md) | Point-in-time feature joins (`ML.FEATURES_AT_TIME`), reusable `MODEL_TYPE='TRANSFORM_ONLY'` (`ML.TRANSFORM`), and **Agent Platform `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`)**. |
| **07.2** | [`02_unified_model_registry_aliases_export_and_hybrid_serving`](./07-mlops-feature-serving-monitoring-and-orchestration/02_unified_model_registry_aliases_export_and_hybrid_serving/README.md) | Registering BQML & BigFrames models in **Agent Platform Model Registry** (`MODEL_REGISTRY='VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES`), `EXPORT MODEL` (`/transform`), and Batch `ML.PREDICT` vs. Online `ScaleToZeroSpec` & `DeploymentResourcePool` Co-Hosting. |
| **07.3** | [`03_sql_data_skew_drift_tfdv_and_vector_genai_monitoring`](./07-mlops-feature-serving-monitoring-and-orchestration/03_sql_data_skew_drift_tfdv_and_vector_genai_monitoring/README.md) | In-warehouse statistical monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`, `ML.TFDV_VALIDATE`) + Vector Index `coverage_percentage` & GenAI token budget health audits. |
| **07.4** | [`04_continuous_training_orchestration_dataform_spark_and_kfp`](./07-mlops-feature-serving-monitoring-and-orchestration/04_continuous_training_orchestration_dataform_spark_and_kfp/README.md) | Closed-loop Continuous Training (`CT`) synthesis across Modules 01–07 comparing **Scheduled Queries** vs. **Dataform (`SQLX` DAGs)** vs. **SQL/Spark Stored Procedures** vs. **Agent Platform `KFP v2` Pipelines**. |

---

## ⚡ Quickstart

```bash
# 1. Generate local synthetic datasets & verify the BigQuery SQL seeder
python3 workshops/bigquery-ai-ml-bigframes/data/setup_workshop_data.py --verify

# 2. Run any lesson's Python/BigFrames demo in offline dry-run mode
python3 workshops/bigquery-ai-ml-bigframes/01-generative-ai-and-managed-sql-functions/02_ai_generate_and_structured_outputs/demo.py --dry-run

# 3. Run the full 26-lesson automated verification suite
python3 workshops/bigquery-ai-ml-bigframes/data/verify_all_lessons.py
```

---

## Verify This Workshop

Run the unified verification suite for `bigquery-ai-ml-bigframes` from the repository root:

```bash
uv run --project tools verify-workshop bigquery-ai-ml-bigframes
```
