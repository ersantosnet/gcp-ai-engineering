# ⚡ Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)

> **Theme:** Cloud-Native Apache Spark 4.x Connect, Open Lakehouse (`BigLake Iceberg v2/v3` & `Delta Lake 4.0 UniForm`), Lightning Engine (`Gluten + Velox`), Distributed L4 GPU ML/DL, Multimodal GenAI Safety Gates & Agentic Spark (`Google ADK 2.x` + `Managed Spark MCP`)

> ⏱️ **Estimated Time:** 3-Day Intensive or 5-Day Deep-Dive (`7 Modules / 25 Lessons / 26 Notebooks`) | 📊 **Level:** L100 $\rightarrow$ L400 Production Engineering | 💰 **Cost:** Managed Spark Serverless & Public BigLake Iceberg (`<\$0.10` per interactive session on GCP)

**Quick Navigation:** [Compass Setup Notebook (`00_setup_and_cloud_lakehouse_compass.ipynb`)](./00_setup_and_cloud_lakehouse_compass.ipynb) • [Instructor Delivery Guide (`INSTRUCTOR_GUIDE.md`)](./INSTRUCTOR_GUIDE.md) • [Infrastructure & Bootstrap Runbook (`infra/README.md`)](./infra/README.md) • [Cheatsheets Index (`cheatsheets/README.md`)](./cheatsheets/README.md) • [Gold-Standard Workshop Blueprint (`architectures/00_gold_standard_workshop_blueprint.md`)](./architectures/00_gold_standard_workshop_blueprint.md)

## 💡 Why This Matters

When datasets grow beyond single-node RAM into hundreds of millions of rows, single-machine ML pipelines fail with out-of-memory errors. **Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)** lets you process, featurize, and train models across distributed partitions in parallel—without writing low-level MapReduce code or risking training-to-test data leakage.

## 🎯 Learning Objectives

By completing **Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Apache Spark ML & PySpark ML Mastery Workshop (`workshops/apache-spark-ml/`)**, including Spark 4.x Connect (`@try_remote_fit`, `RemoteModelRef`), Catalyst 4-phase query optimization, Tungsten `UnsafeRow`, and Lightning Engine (Apache Gluten + Meta Velox C++).
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) across **Google Cloud BigLake Iceberg v2/v3**, **Delta Lake 4.0 UniForm**, **L4 GPU `SparkXGBClassifier`**, **`TorchDistributor` DDP**, **DeepSpeed ZeRO-2**, **Ray-on-Spark (`RayDP`)**, **Spark 4.0 `VARIANT` + `gemini-embedding-2` Hybrid RAG**, and **Google ADK 2.x + Public Managed Spark MCP (`https://dataproc.googleapis.com/mcp`)**.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as pre-split data leakage, barrier dynamic-allocation deadlocks, or unscreened PII/prompt-injection attacks) by enforcing `Pipeline` encapsulation, **Cloud DLP BEFORE Regional Model Armor**, and deterministic owner-scoped teardown (`teardown_lakehouse.py`).

## 🛠️ Required Resources & Prerequisites

- **Python & `uv` Client Environment:**
  - Python `3.12+` and [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/apache-spark-ml`).
- **Google Cloud Execution (Managed Service for Apache Spark & Open Lakehouse):**
  - A Google Cloud Project with **Managed Service for Apache Spark** (Dataproc Serverless / Spark Connect), **BigLake Iceberg REST Catalog** ([Public Lakehouse Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)), and **BigQuery Studio Apache Spark** enabled (see [`infra/README.md`](./infra/README.md), [`INSTRUCTOR_GUIDE.md`](./INSTRUCTOR_GUIDE.md), and [`.env.example`](./.env.example)).
  - IAM Roles: `roles/dataproc.worker`, `roles/bigquery.jobUser`, `roles/biglake.admin`, `roles/storage.objectUser`, `roles/dlp.user`, `roles/modelarmor.user`, `roles/aiplatform.user`, and `roles/mcp.toolUser`.

Welcome to the **Apache Spark ML & PySpark ML Mastery Workshop**, grounded in the official Apache Spark ML documentation ([`ml-guide.html`](https://spark.apache.org/docs/latest/ml-guide.html), [`ml-datasource.html`](https://spark.apache.org/docs/latest/ml-datasource.html), and [`pyspark.ml.html`](https://spark.apache.org/docs/latest/api/python/reference/pyspark.ml.html)) and Google Cloud Managed Spark best practices.

## 🌟 Pedagogical Architecture: Cloud-Native Lesson Bundle

Every lesson across all **7 Modules (25 Lessons)** is self-contained in its own directory and includes **4 engineering deliverables** (plus the 5-badge root setup notebook [`00_setup_and_cloud_lakehouse_compass.ipynb`](./00_setup_and_cloud_lakehouse_compass.ipynb)):

1. 📖 **`README.md` (Deep Technical Lecture & Documentation Index)**:
   - Architectural deep dive into Spark Connect gRPC execution, `Estimator` / `Transformer` / `PipelineModel` execution graphs, and numerical stability.
   - Visual **Mermaid DAG & execution diagrams**.
   - Production best practices (`from pyspark.ml.functions import vector_to_array`, strict temporal/random split before `.fit()`, Spark-side aggregations before `.limit().toPandas()`, and `F.broadcast()` lookup joins).
   - **`## Official Apache Spark ML Documentation References`** table with direct clickable links to the underlying `https://spark.apache.org/docs/latest/...` guides and `pyspark.ml.*` / `pyspark.mllib.*` API reference pages.
2. 📓 **`demo.ipynb` (Interactive 5-Runtime Cloud Jupyter Notebook)**:
   - Runs across **Consumer Google Colab**, **Colab Enterprise**, **Vertex AI Workbench**, **BigQuery Studio**, and **Local `uv` Spark Connect Client** backed by Google Cloud **Managed Service for Apache Spark** (`ManagedSparkSession` & Serverless Batches).
   - Every code cell is followed by a **Markdown narrative cell** analyzing the mathematical and distributed systems results, Matplotlib charts, and an interactive **Break-It at Scale** diagnostic stage.
3. 🐍 **`demo.py` (Standalone Cloud PySpark CLI Script)**:
   - Runnable from the terminal (`uv run --directory workshops/apache-spark-ml python ...`) with headless Matplotlib output (`matplotlib.use("Agg")`).
4. 🛠️ **`exercise.py` & `solution.py` (Hands-On PySpark ML Engineering Challenge)**:
   - Standalone engineering exercise with guided `TODO` starter scaffolding and an automated verification harness.

## 🏛️ Cloud-Native Execution Engine (Spark Connect + Managed Spark Serverless)

```mermaid
flowchart LR
    subgraph SourceData["Open Lakehouse & BigQuery Datasets"]
        D1["Public Lakehouse Iceberg (gs://lakehouse-public-data)"]
        D2["NYC Taxi Iceberg (gs://biglake-public-nyc-taxi-iceberg)"]
        D3["Writable Medallion Lakehouse (project_lakehouse)"]
    end

    subgraph PipelineDAG["Leakage-Free pyspark.ml.Pipeline"]
        P1["Train / Test Split Before .fit()"]
        P2["Imputer + StringIndexer + OneHotEncoder"]
        P3["VectorAssembler + StandardScaler"]
        P4["Estimator (XGBoost GPU / ALS / TorchDistributor / CrossValidator)"]
    end

    subgraph Runtime["Google Cloud Managed Spark"]
        R1["ManagedSparkSession 3.0 / 2.3 Lightning Engine"]
        R2["Dataproc Serverless Batch & Ephemeral L4 GPUs"]
    end

    SourceData --> P1 --> P2 --> P3 --> P4 --> Runtime
```

### Quickstart Commands

```bash
# 1. Sync the dedicated Python 3.12 uv virtual environment
uv sync --directory workshops/apache-spark-ml

# 2. Preview Terraform / Lakehouse bootstrap configuration offline
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/bootstrap_lakehouse.py --dry-run

# 3. Run the fast (<5s) offline spark_ml_lab unit test suite
workshops/apache-spark-ml/.venv/bin/pytest workshops/apache-spark-ml/tests -v

# 4. Preview deterministic resource teardown offline
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py --dry-run
```

## 🗺️ 7-Module, 25-Lesson Cloud AI Engineering Curriculum (`26` Notebooks)

| Module Directory | Lessons | Module Theme & Core Technologies | Companion Lecture & Architecture Blueprint |
| :--- | :---: | :--- | :--- |
| **`00` (Root Compass)** | `1` (`00`) | [`00_setup_and_cloud_lakehouse_compass.ipynb`](./00_setup_and_cloud_lakehouse_compass.ipynb) & [`infra/README.md`](./infra/README.md) — Step-0 ADC pre-flight, 3-Tier dataset resolver, `ManagedSparkSession`, and owner-scoped teardown | [Architecture 00 (`00_gold_standard_workshop_blueprint.md`)](./architectures/00_gold_standard_workshop_blueprint.md) |
| **`01_spark_connect_and_pipelines`** | `4` (`01.1`–`01.4`) | Spark 4.x Connect gRPC + Arrow topology (`01.1_spark_connect_and_serverless_architecture`), Catalyst/Tungsten & `VectorUDT` sparse-vs.-dense linear algebra (sparse wins below ~two-thirds non-zero: `12` bytes per stored entry vs. `8` per dense slot, `12 * nnz + 28 < 8 * d + 12`; `01.2_catalyst_tungsten_and_distributed_linalg`), `Summarizer` & hypothesis tests (`01.3_distributed_statistical_testing_and_eda`), and `@try_remote_fit` / `RemoteModelRef` persistence (`01.4_leakage_free_ml_pipelines_and_persistence`) | [Lecture 01](./lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md) • [Architecture 01](./architectures/01_spark_connect_ml_and_catalyst_execution_topology.md) |
| **`02_open_lakehouse_feature_engineering`** (`02_open_lakehouse_and_feature_engineering`) | `4` (`02.1`–`02.4`) | BigLake Iceberg REST catalog, Format v3 Puffin deletion vectors & WAP branching (`02.1_lakehouse_iceberg_wap_compaction_and_time_travel`), Delta Lake 4.0 `UniForm` + Liquid Clustering (`02.2_delta_lake_uniform_cdf_and_liquid_clustering`), BigQuery Storage API & high-cardinality feature pipelines (`02.3_bigquery_storage_api_and_spark_stored_procedures`), and LSH similarity joins (`02.4_locality_sensitive_hashing_and_entity_dedup`) | [Lecture 02](./lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md) • [Architecture 02](./architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md) |
| **`03_lightning_engine_and_acceleration`** (`03_lightning_engine_and_finops`) | `3` (`03.1`–`03.3`) | Managed Spark `2.3` Premium Lightning Engine Gluten + Velox & `run-nqe-tool` qualification (`03.1_lightning_engine_velox_and_nqe_qualification`), AQE skew-join splitting & Iceberg SPJ (`03.2_aqe_skew_mitigation_and_shuffle_tuning`), and Google Axion `c4a-standard-*` ARM64 + Autotuning + DWS Flex Start FinOps (`03.3_axion_arm_autotuning_and_spark_finops`) | [Lecture 03](./lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md) • [Architecture 03](./architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md) |
| **`04_distributed_ml_xgboost_and_als`** (`04_distributed_classical_ml_and_xgboost`) | `4` (`04.1`–`04.4`) | Distributed OWL-QN / PLANET classifiers, regressors & survival models (`04.1_distributed_glm_tree_ensembles_and_survival`), L4 GPU `SparkXGBClassifier` Rabit AllReduce (`04.2_gpu_xgboost_on_managed_spark_l4`), blocked `ALS` (`coldStartStrategy="drop"`), clustering, FPM & `CrossValidator` (`04.3_als_recommendations_clustering_fpm_and_tuning`), and legacy `pyspark.mllib` migration (`04.4_mllib_rdd_to_dataframe_ml_migration`) | [Lecture 04](./lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) • [Architecture 04](./architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) |
| **`05_distributed_deep_learning_and_inference`** (`05_distributed_deep_learning_and_ray`) | `3` (`05.1`–`05.3`) | Barrier gang-scheduled `TorchDistributor` DDP on Serverless L4 GPUs (`05.1_torch_distributor_ddp_on_serverless_gpus`), multi-node DeepSpeed ZeRO-2 & Ray-on-Spark with DWS Flex Start (`05.2_multinode_deepspeed_and_ray_on_spark`), and zero-copy Arrow `predict_batch_udf` + `ModelCache` (`05.3_arrow_predict_batch_udf_and_model_cache`) | [Lecture 05](./lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md) • [Architecture 05](./architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md) |
| **`06_multimodal_genai_and_embeddings`** (`06_multimodal_genai_and_safety_gates`) | `3` (`06.1`–`06.3`) | Spark 4.0 binary `VARIANT` RAG ETL with mandatory **Cloud DLP BEFORE Regional Model Armor** & `gemini-3.8-flash` (`06.1_spark4_variant_rag_dlp_and_model_armor`), `gemini-embedding-2` multimodal LSH + BigQuery `VECTOR_SEARCH` hybrid RAG (`06.2_multimodal_embeddings_and_hybrid_ml`), and cross-engine Spark vs. BigQuery `AI.GENERATE_TABLE` vs. BigFrames (`06.3_spark_vs_bigquery_ai_and_bigframes`) | [Lecture 06](./lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md) • [Architecture 06](./architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md) |
| **`07_enterprise_mlops_and_agentic_spark`** | `4` (`07.1`–`07.4`) | Watermarked Structured Streaming `transformWithState` to BigLake & Vertex AI `FeatureOnlineStore` (`07.1_structured_streaming_transformwithstate_and_feature_store`), PSI drift detection & 4-stage KFP v2 `DataprocPySparkBatchOp` DAG (`07.2_vertex_pipelines_kfp_and_model_registry`), Public Managed Spark MCP (`https://dataproc.googleapis.com/mcp`) & BigQuery MCP (`07.3_managed_spark_and_bigquery_mcp_servers`), and Google ADK 2.x Multi-Agent Lakehouse Capstone (`07.4_adk2_agentic_lakehouse_ml_capstone`) | [Lecture 07](./lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md) • [Architecture 07](./architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md) |

### Complete 25-Lesson Directory & Capability Index

| Lesson ID | Module Folder | Lesson Directory Name | Primary PySpark 4.x & Google Cloud Capabilities |
| :---: | :--- | :--- | :--- |
| **`00`** | `(Root)` | [`00_setup_and_cloud_lakehouse_compass.ipynb`](./00_setup_and_cloud_lakehouse_compass.ipynb) | Step-0 ADC pre-flight, 3-Tier dataset cascade, `ManagedSparkSession`, owner-scoped teardown |
| **`01.1`** | `01_spark_connect_and_pipelines` | `01.1_spark_connect_and_serverless_architecture` | Spark Connect gRPC/Arrow wire protocol, Serverless sessions, runtime execution topology |
| **`01.2`** | `01_spark_connect_and_pipelines` | `01.2_catalyst_tungsten_and_distributed_linalg` | 4-phase Catalyst plans, Tungsten `UnsafeRow`, `DenseVector` vs. `SparseVector` (sparse wins below ~two-thirds non-zero: `12`B stored entry vs. `8`B dense slot, `12 * nnz + 28 < 8 * d + 12`) |
| **`01.3`** | `01_spark_connect_and_pipelines` | `01.3_distributed_statistical_testing_and_eda` | `Summarizer`, `Correlation` (`pearson`/`spearman`), `ChiSquareTest`, `KolmogorovSmirnovTest` |
| **`01.4`** | `01_spark_connect_and_pipelines` | `01.4_leakage_free_ml_pipelines_and_persistence` | `@try_remote_fit`, `RemoteModelRef`, `AttributeRelation`, leakage-free `Pipeline`, `MLWritable` |
| **`02.1`** | `02_open_lakehouse_feature_engineering` | `02.1_lakehouse_iceberg_wap_compaction_and_time_travel` | BigLake Iceberg REST catalog, Format v3 Puffin deletion vectors, WAP branching, time-travel |
| **`02.2`** | `02_open_lakehouse_feature_engineering` | `02.2_delta_lake_uniform_cdf_and_liquid_clustering` | Delta Lake 4.0 `UniForm` Iceberg metadata, `CLUSTER BY` Liquid Clustering, Change Data Feed |
| **`02.3`** | `02_open_lakehouse_feature_engineering` | `02.3_bigquery_storage_api_and_spark_stored_procedures` | BigQuery Storage API, `Imputer`, `RFormula`, `TargetEncoder`, `FeatureHasher`, `PCA` |
| **`02.4`** | `02_open_lakehouse_feature_engineering` | `02.4_locality_sensitive_hashing_and_entity_dedup` | `ElementwiseProduct`, `VectorSlicer`, `BucketedRandomProjectionLSH`, `MinHashLSH` |
| **`03.1`** | `03_lightning_engine_and_acceleration` | `03.1_lightning_engine_velox_and_nqe_qualification` | Managed Spark `2.3` Premium `spark.dataproc.lightningEngine.runtime=native`, `run-nqe-tool` |
| **`03.2`** | `03_lightning_engine_and_acceleration` | `03.2_aqe_skew_mitigation_and_shuffle_tuning` | Adaptive Query Execution (`AQE`) coalescing, skew-join splitting & Iceberg SPJ |
| **`03.3`** | `03_lightning_engine_and_acceleration` | `03.3_axion_arm_autotuning_and_spark_finops` | Google Axion ARM64 (`c4a-standard-*` + `hyperdisk-balanced`), Autotuning & DWS Flex Start FinOps |
| **`04.1`** | `04_distributed_ml_xgboost_and_als` | `04.1_distributed_glm_tree_ensembles_and_survival` | OWL-QN/L-BFGS classifiers, regressors, survival (`AFTSurvivalRegression`) & PLANET trees |
| **`04.2`** | `04_distributed_ml_xgboost_and_als` | `04.2_gpu_xgboost_on_managed_spark_l4` | Barrier L4 GPU `SparkXGBClassifier(tree_method="hist", device="cuda")`, Rabit AllReduce |
| **`04.3`** | `04_distributed_ml_xgboost_and_als` | `04.3_als_recommendations_clustering_fpm_and_tuning` | Blocked `ALS(coldStartStrategy="drop")`, `RankingEvaluator`, `KMeans`, `LDA`, `FPGrowth`, `CrossValidator` |
| **`04.4`** | `04_distributed_ml_xgboost_and_als` | `04.4_mllib_rdd_to_dataframe_ml_migration` | Serverless Batch `pyspark.mllib` RDD to Spark 4.x `pyspark.ml` Connect parity migration |
| **`05.1`** | `05_distributed_deep_learning_and_inference` | `05.1_torch_distributor_ddp_on_serverless_gpus` | Gang-scheduled `TorchDistributor(num_processes=N, local_mode=False, use_gpu=True)` PyTorch DDP |
| **`05.2`** | `05_distributed_deep_learning_and_inference` | `05.2_multinode_deepspeed_and_ray_on_spark` | Multi-node DeepSpeed ZeRO-2 & Ray-on-Spark (`RayDP`) on DWS Flex Start L4 GPU clusters |
| **`05.3`** | `05_distributed_deep_learning_and_inference` | `05.3_arrow_predict_batch_udf_and_model_cache` | Zero-copy Arrow `predict_batch_udf` + process-level `ModelCache` singleton (`O(1)` weight load) |
| **`06.1`** | `06_multimodal_genai_and_embeddings` | `06.1_spark4_variant_rag_dlp_and_model_armor` | Spark 4.0 binary `VARIANT`, **Cloud DLP BEFORE Regional Model Armor** & `gemini-3.8-flash` |
| **`06.2`** | `06_multimodal_genai_and_embeddings` | `06.2_multimodal_embeddings_and_hybrid_ml` | `gemini-embedding-2` multimodal vectors, hybrid LSH + BigQuery `VECTOR_SEARCH` RRF |
| **`06.3`** | `06_multimodal_genai_and_embeddings` | `06.3_spark_vs_bigquery_ai_and_bigframes` | Cross-engine Spark `mapInArrow` vs. BigQuery `AI.GENERATE_TABLE` vs. BigFrames benchmark |
| **`07.1`** | `07_enterprise_mlops_and_agentic_spark` | `07.1_structured_streaming_transformwithstate_and_feature_store` | Watermarked Structured Streaming `transformWithState` & dual-tier Vertex AI `FeatureOnlineStore` |
| **`07.2`** | `07_enterprise_mlops_and_agentic_spark` | `07.2_vertex_pipelines_kfp_and_model_registry` | Population Stability Index ($\text{PSI} \ge 0.25$) drift gate & 4-stage Vertex AI KFP v2 DAG |
| **`07.3`** | `07_enterprise_mlops_and_agentic_spark` | `07.3_managed_spark_and_bigquery_mcp_servers` | Public Google-hosted Managed Spark MCP (`https://dataproc.googleapis.com/mcp`) & BigQuery MCP |
| **`07.4`** | `07_enterprise_mlops_and_agentic_spark` | `07.4_adk2_agentic_lakehouse_ml_capstone` | Google ADK 2.x Multi-Agent Autonomous Lakehouse SRE, Drift Retraining & FinOps Capstone |

## 📐 Math Intuition Map

Every mathematical and systems sizing rule in this workshop starts with plain-English operational intuition, Spark knob trade-offs, and concise Python/NumPy expressions, while multi-step derivations live in [`learning/00-math-for-ai/`](../../learning/00-math-for-ai/README.md). Use the bidirectional [**Math Concept Index (`concept_index.md`)**](../../learning/00-math-for-ai/concept_index.md) to jump between all 25 Spark ML lessons and their first-principles primers:

- **Sketching & Distributed Aggregation Primers:** [Hashing and similarity sketches (`00/08`)](../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) (`FeatureHasher`, `MinHashLSH`, OR-amplification, `Vector.compressed`) and [Distributed aggregation and parallelism (`00/09`)](../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) (Chan parallel variance, Gramian `treeAggregate`, `approxQuantile`, Ring-AllReduce, AQE skew splitting, key salting).
- **Going Deeper Derivations (`concept_index.md` Appendix):** Self-contained derivations and verified NumPy implementations for [Weibull AFT right-censoring](../../learning/00-math-for-ai/concept_index.md#weibull-aft-and-right-censoring) (`04.1`), [ALS-WR implicit feedback](../../learning/00-math-for-ai/concept_index.md#als-wr-and-implicit-feedback) (`04.3`), and [OWL-QN orthant clipping](../../learning/00-math-for-ai/concept_index.md#owl-qn-orthant-clipping) (`04.1`, `04.4`).

## 📚 Reference Hub (24 Theoretical Lectures, Architectures, Cheatsheets & Marp Slide Decks)

### 1. Theoretical Lectures (`lectures/01..07_*.md`)
1. [Lecture 01 — Spark 4.x Connect, Catalyst Optimizer, Tungsten Memory & ML Pipelines](./lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md)
2. [Lecture 02 — Open Lakehouse: BigLake Iceberg v2/v3, Delta Lake 4.0 UniForm, Feature Engineering & LSH](./lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md)
3. [Lecture 03 — Lightning Engine (Gluten + Velox), NQE Qualification, AQE Skew Joins & C4A Axion FinOps](./lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md)
4. [Lecture 04 — Distributed Classical ML, GPU-Accelerated XGBoost, Blocked ALS & Legacy MLlib Migration](./lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md)
5. [Lecture 05 — Distributed Deep Learning: TorchDistributor DDP, DeepSpeed ZeRO-2, RayDP & Arrow Batch Inference](./lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md)
6. [Lecture 06 — Multimodal VARIANT Lakehouse, Hybrid RAG, Cloud DLP, Regional Model Armor & Cross-Engine Gemini](./lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md)
7. [Lecture 07 — Enterprise MLOps: Streaming Feature Store, Vertex AI Pipelines, Managed Spark MCP & Google ADK 2.x Capstone](./lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md)

### 2. Architecture Topologies (`architectures/00..07_*.md`)
- [Architecture 00 — Gold-Standard Workshop Blueprint & 5-Runtime Execution Matrix](./architectures/00_gold_standard_workshop_blueprint.md)
- [Architecture 01 — Spark Connect ML & Catalyst Execution Topology (`try_remote_fit`, `RemoteModelRef`, `AttributeRelation`)](./architectures/01_spark_connect_ml_and_catalyst_execution_topology.md)
- [Architecture 02 — Borderless Lakehouse: BigLake Iceberg WAP & Delta Lake 4.0 UniForm Topology](./architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md)
- [Architecture 03 — Lightning Engine (Apache Gluten + Meta Velox) & Google Axion ARM Topology](./architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md)
- [Architecture 04 — Distributed Classical ML, Rabit L4 GPU XGBoost & ALS Blocking Topology](./architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md)
- [Architecture 05 — Gang-Scheduled DDP (`TorchDistributor`), DeepSpeed ZeRO-2, `RayDP` & `ModelCache` Topology](./architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)
- [Architecture 06 — Spark 4.0 `VARIANT` RAG, Cloud DLP $\rightarrow$ Regional Model Armor & Cross-Engine GenAI Topology](./architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md)
- [Architecture 07 — Watermarked Streaming Feature Store, KFP v2, Public Managed Spark MCP & Google ADK 2.x Topology](./architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md)

### 3. Quick-Reference Engineering Cheatsheets (`cheatsheets/`)
- [Cheatsheets Index (`cheatsheets/README.md`)](./cheatsheets/README.md)
- [Cheatsheet 01 — Managed Spark Runtime (`2.3` vs `3.0` vs GCE) & Lightning Engine Matrix](./cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md)
- [Cheatsheet 02 — BigLake Iceberg Format v3, WAP Branches & Delta Lake 4.0 UniForm Reference](./cheatsheets/02_biglake_iceberg_v3_and_delta_uniform_reference.md)
- [Cheatsheet 03 — PySpark ML Connect Pipelines, `CrossValidator`, `vector_to_array` & Evaluators](./cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md)
- [Cheatsheet 04 — L4 GPU `SparkXGBClassifier`, `TorchDistributor` DDP, DeepSpeed ZeRO-2 & `RayDP` Guide](./cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)
- [Cheatsheet 05 — FinOps, DWS Flex Start, C4A Axion ARM64, AQE & Deterministic Teardown Checklist](./cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md)
- [Cheatsheet 06 — Complete Legacy `pyspark.mllib` (RDD) to Spark 4.x `pyspark.ml` (DataFrame) Migration Catalog](./cheatsheets/06_mllib_to_spark4_migration.md)

### 4. Marp Presentation Slide Decks (`slides/01..03_*.md`) & Instructor Guide
- [Slide Deck 01 — Apache Spark 4.x Connect, Open Lakehouse & Lightning Engine (`Modules 00–03`)](./slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md)
- [Slide Deck 02 — Distributed GPU ML, Deep Learning & Arrow Inference (`Modules 04–05`)](./slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md)
- [Slide Deck 03 — Multimodal GenAI, Safety Gates, MLOps & Agentic Spark (`Modules 06–07`)](./slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md)
- [Instructor Delivery Guide (`INSTRUCTOR_GUIDE.md` — 3-Day & 5-Day Schedules, Pre-Flight & Troubleshooting)](./INSTRUCTOR_GUIDE.md)

## Verify This Workshop

Run the unified verification suite for `apache-spark-ml` from the repository root:

```bash
uv run --project tools verify-workshop apache-spark-ml
```

## License & Public Dataset Attribution

- **Source Code & Curriculum License:** All source code, Jupyter notebooks (`.ipynb`), lectures, architecture blueprints, cheatsheets, and infrastructure templates in this workshop are licensed under the **Apache License, Version 2.0 (`Apache-2.0`)** (Copyright 2026 Eri Santos).
- **Public Lakehouse & BigQuery Datasets Attribution:**
  - **Google Cloud Public Lakehouse Datasets (`gs://lakehouse-public-data` & `gs://biglake-public-nyc-taxi-iceberg`):** Curated Apache Iceberg & Delta Lake datasets provided via [Google Cloud Open Data Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets).
  - **NYC TLC Trip Record Data (`bigquery-public-data.new_york_taxi_trips.tlc_yellow_trips_2022` & `nyc_taxi_iceberg.nyc_taxi_iceberg.taxi_trips`):** Provided by the New York City Taxi and Limousine Commission (TLC) under public terms of use.
  - **Google Trends & TheLook eCommerce (`bigquery-public-data.google_trends`, `bigquery-public-data.thelook_ecommerce`):** Provided via Google Cloud Public Datasets for analytical and machine learning benchmarking.
  - **Austin Bikeshare, Chicago Taxi Trips & USA Names (`bigquery-public-data.austin_bikeshare.bikeshare_trips`, `bigquery-public-data.chicago_taxi_trips.taxi_trips`, `bigquery-public-data.usa_names.usa_1910_current`):** Provided via Google Cloud Public Datasets under public municipal and US Census / SSA public domain terms.
  - **Stack Overflow Archive (`bigquery-public-data.stackoverflow.posts_questions`):** User-contributed technical Q&A archive licensed under **CC BY-SA 4.0** (Stack Exchange, Inc.).
  - **Palmer Penguins, ULB Credit Card Fraud & Census Adult Income (`bigquery-public-data.ml_datasets.penguins`, `bigquery-public-data.ml_datasets.ulb_fraud_detection`, `bigquery-public-data.ml_datasets.census_adult_income`):** Provided via Google Cloud Public ML Datasets (`CC0` / Open Database License / UCI Machine Learning Repository attribution).
  - **MovieLens Collaborative Filtering Benchmark (`movielens`):** GroupLens Research (University of Minnesota) benchmark ratings structure used for `pyspark.ml.recommendation.ALS` evaluation.
