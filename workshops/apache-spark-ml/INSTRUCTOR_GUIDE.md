# Instructor Delivery Guide — Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering

Welcome to the Instructor Delivery Guide for **`workshops/apache-spark-ml/`**. This workshop delivers an end-to-end L100 $\rightarrow$ L400 production engineering curriculum covering **Apache Spark 4.x Connect**, **Google Cloud BigLake Iceberg v2/v3 & Delta Lake 4.0 UniForm**, **Lightning Engine (Apache Gluten + Meta Velox C++)**, **Distributed GPU ML (`SparkXGBClassifier`, `TorchDistributor`, DeepSpeed ZeRO-2, Ray-on-Spark)**, **Multimodal GenAI with Mandatory Cloud DLP $\rightarrow$ Regional Model Armor Safety Gates**, and **Autonomous Lakehouse Operations via Public Managed Spark MCP & Google ADK 2.x**.

**Quick Navigation:** [Workshop Root README](./README.md) • [Compass Notebook (`00_setup_and_cloud_lakehouse_compass.ipynb`)](./00_setup_and_cloud_lakehouse_compass.ipynb) • [Infrastructure & Bootstrap Runbook (`infra/README.md`)](./infra/README.md) • [Cheatsheets Index (`cheatsheets/README.md`)](./cheatsheets/README.md)

## 1. Instructor Pre-Class Bootstrap & Provisioning Checklist

Run the following pre-flight steps **24 hours before Day 1** (and verify again **30 minutes before Day 1 kickoff**) to ensure that Google Cloud APIs, IAM roles, staging buckets, BigLake Iceberg catalog tables, and Python virtual environments are ready across all participant workstations.

### 1.1 Automated Environment & Lakehouse Bootstrap (`bootstrap_lakehouse.py`)

```bash
# 1. Synchronize the workshop Python 3.12 virtual environment via uv
cd /path/to/gcp-ai-engineering/workshops/apache-spark-ml
uv sync

# 2. Verify offline/dry-run pre-flight configuration (zero cloud mutation)
./.venv/bin/python infra/bootstrap_lakehouse.py --dry-run

# 3. Execute live GCP lakehouse bootstrap (creates staging bucket, BigQuery dataset, and seeded BigLake Iceberg tables)
export GOOGLE_CLOUD_PROJECT="my-project-id"
export GOOGLE_CLOUD_REGION="us-central1"
./.venv/bin/python infra/bootstrap_lakehouse.py
```

### 1.2 Mandatory GCP APIs & IAM Roles Verification Table

| Google Cloud Service / Capability | Required Enabled API | Required Participant / Runtime IAM Roles | Modules Using Service |
| :--- | :--- | :--- | :--- |
| **Managed Service for Apache Spark** | `dataproc.googleapis.com` | `roles/dataproc.editor`, `roles/dataproc.worker` | `00`, `01`–`07` |
| **BigLake Iceberg REST Catalog & BigQuery** | `biglake.googleapis.com`, `bigquery.googleapis.com` | `roles/biglake.admin`, `roles/bigquery.dataEditor`, `roles/bigquery.jobUser` | `00`, `01`–`07` |
| **Cloud Storage Lakehouse & Staging** | `storage.googleapis.com` | `roles/storage.objectAdmin` (on `gs://my-project-id-spark-staging`) | `00`, `01`–`07` |
| **Cloud Sensitive Data Protection (DLP)** | `dlp.googleapis.com` | `roles/dlp.user`, `roles/dlp.deidentifyTemplatesReader` | `06.1`–`06.3` |
| **Regional Google Cloud Model Armor** | `modelarmor.googleapis.com` (`modelarmor.us-central1.rep.googleapis.com`) | `roles/modelarmor.user` | `06.1`–`06.3` |
| **Vertex AI Gemini, Feature Store & Pipelines** | `aiplatform.googleapis.com` | `roles/aiplatform.user` | `06.1`–`06.3`, `07.1`, `07.2`, `07.4` |
| **Public Managed Spark & BigQuery MCP** | `dataproc.googleapis.com`, `bigquery.googleapis.com` | `roles/mcp.toolUser` | `07.3`, `07.4` |

### 1.3 Multi-Region L4 GPU & DWS Flex Start Pre-Warm Strategy (`Modules 04–05`)

- Lessons `04.2` (`SparkXGBClassifier`), `05.1` (`TorchDistributor`), and `05.2` (`DeepspeedTorchDistributor` ZeRO-2 & `RayDP`) execute on **Managed Service for Apache Spark Serverless L4 GPU batches** (`submit_serverless_batch(..., enable_l4_gpu=True)`) and **auto-expiring Dataproc on GCE `3.0-ml-ubuntu24` L4 GPU clusters** (`ensure_gce_gpu_cluster(..., dws_flex_start=True)`).
- When running live GPU clusters for a large cohort, pre-warm or stagger calls to `spark_ml_lab.clusters.ensure_gce_gpu_cluster(..., dws_flex_start=True)` across the automatic multi-region fallback list (`us-central1`, `us-east4`, `us-west1`, `us-east1`).

## 2. Complete 24-File Reference Hub Matrix (Lectures, Architectures, Cheatsheets & Slide Decks)

Instructors and participants can open the complete Reference Hub directly from this table during each module lecture and lab briefing.

### 2.1 Theoretical Lectures (`lectures/01..07_*.md`)

| Module | Theoretical Lecture Document | Core Intuitions & Architectural Topics |
| :---: | :--- | :--- |
| **`01`** | [Lecture 01 — Spark Connect, Catalyst, Tungsten & ML Pipelines](./lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md) | gRPC/Arrow Connect protocol, 4-phase Catalyst, `UnsafeRow`, `SparseVector` two-thirds rule (`12 * nnz + 28 < 8 * d + 12`), `Summarizer`, `@try_remote_fit` & `RemoteModelRef` |
| **`02`** | [Lecture 02 — Open Lakehouse, Iceberg v2/v3, Delta UniForm & LSH](./lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md) | BigLake Iceberg REST catalog, v3 Puffin deletion vectors, WAP branches, Delta 4.0 UniForm + Liquid Clustering, `FeatureHasher`, LSH similarity |
| **`03`** | [Lecture 03 — Lightning Engine, Gluten/Velox, AQE & Axion FinOps](./lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md) | Substrait plans, Apache Gluten JNI + Meta Velox C++ SIMD, `run-nqe-tool`, AQE dynamic coalescing/skew splitting, `c4a-standard-*` ARM64 FinOps |
| **`04`** | [Lecture 04 — Distributed Classical ML, GPU XGBoost, ALS & Migration](./lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | OWL-QN/L-BFGS, PLANET histograms, `CrossValidator(parallelism=4)`, GPU `SparkXGBClassifier` Rabit AllReduce, blocked `ALS`, `mllib` migration |
| **`05`** | [Lecture 05 — Distributed Deep Learning: TorchDistributor, DeepSpeed, RayDP & Arrow](./lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md) | Barrier gang scheduling, PyTorch DDP Ring-AllReduce, DeepSpeed ZeRO-2 ($16\Psi \rightarrow (2 + 14/N_g)\Psi$), `RayDP` ASHA HPO, `predict_batch_udf` + `ModelCache` |
| **`06`** | [Lecture 06 — Multimodal VARIANT, Hybrid RAG, Cloud DLP, Model Armor & Gemini](./lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md) | Spark 4.0 binary `VARIANT`, `gemini-embedding-2`, hybrid LSH + TF-IDF RRF, Cloud DLP **BEFORE** Regional Model Armor, `AI.GENERATE_TABLE` |
| **`07`** | [Lecture 07 — Enterprise MLOps: Streaming Feature Store, KFP, Managed Spark MCP & ADK](./lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md) | Structured Streaming watermarks, dual-tier Vertex AI Feature Store, PSI drift math, 4-stage KFP v2 DAG, Managed Spark MCP & Google ADK 2.x |

### 2.2 Architecture Topologies (`architectures/00..07_*.md`)

| Scope | Architecture Blueprint Document | Primary System Topology & Dataflow Diagrams |
| :---: | :--- | :--- |
| **`00` (All)** | [Architecture 00 — Gold-Standard Workshop Blueprint](./architectures/00_gold_standard_workshop_blueprint.md) | 5-Runtime execution matrix, 3-Tier data cascade, 7-Module map, and owner-scoped teardown lifecycle |
| **`01`** | [Architecture 01 — Spark Connect ML & Catalyst Execution Topology](./architectures/01_spark_connect_ml_and_catalyst_execution_topology.md) | Thin Connect client gRPC/Arrow wire protocol, `@try_remote_fit`, `RemoteModelRef`, `AttributeRelation`, and `UnsafeRow` |
| **`02`** | [Architecture 02 — Borderless Lakehouse: Iceberg WAP & Delta UniForm Topology](./architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md) | BigLake Iceberg REST catalog, v3 Puffin deletion vectors, Write-Audit-Publish branching, and Delta 4.0 UniForm |
| **`03`** | [Architecture 03 — Lightning Engine, Gluten/Velox & Axion ARM Topology](./architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md) | Substrait plan offload to Meta Velox C++, `run-nqe-tool` qualification, AQE skew splitting, and C4A Axion ARM64 |
| **`04`** | [Architecture 04 — Distributed ML, Rabit GPU XGBoost & ALS Blocking Topology](./architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md) | `CrossValidator` concurrency, barrier L4 GPU `SparkXGBClassifier` Rabit ring, and `ALS` `InBlock`/`OutBlock` routing |
| **`05`** | [Architecture 05 — Gang-Scheduled DDP, DeepSpeed ZeRO, RayDP & ModelCache Topology](./architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md) | `TorchDistributor` NCCL ring, DWS Flex Start DeepSpeed ZeRO-2 sharding, `RayDP` actors, and `predict_batch_udf` |
| **`06`** | [Architecture 06 — VARIANT RAG, Cloud DLP, Model Armor & Cross-Engine GenAI Topology](./architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md) | Spark 4.0 `VARIANT`, `gemini-embedding-2` hybrid RAG, Cloud DLP $\rightarrow$ Regional Model Armor gate, and BigQuery AI |
| **`07`** | [Architecture 07 — Streaming Feature Store, KFP, Managed Spark MCP & ADK Topology](./architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md) | Watermarked streaming to BigLake/FeatureOnlineStore, PSI-triggered KFP v2 DAG, Managed Spark MCP, and ADK 2.x agent |

### 2.3 Engineering Cheatsheets (`cheatsheets/README.md` & `01..06_*.md`) & Marp Slide Decks (`slides/01..03_*.md`)

| Reference Category | Clickable Document Link | Primary Engineering Scope |
| :--- | :--- | :--- |
| **Cheatsheets Index** | [Cheatsheets Hub (`cheatsheets/README.md`)](./cheatsheets/README.md) | Master index of all 6 quick-reference engineering cheatsheets |
| **Cheatsheet 01** | [01 — Managed Spark Runtime & Lightning Matrix](./cheatsheets/01_managed_spark_runtime_and_lightning_matrix.md) | Dataproc Serverless `2.3` vs. `3.0`, GCE `3.0-ml-ubuntu24` / `2.3-ubuntu22`, Lightning Engine & `run-nqe-tool` |
| **Cheatsheet 02** | [02 — BigLake Iceberg v3 & Delta UniForm Reference](./cheatsheets/02_biglake_iceberg_v3_and_delta_uniform_reference.md) | BigLake REST catalog, Iceberg v3 Puffin deletion vectors, WAP DDL & Delta 4.0 UniForm |
| **Cheatsheet 03** | [03 — PySpark ML Connect Pipeline & Tuning Patterns](./cheatsheets/03_pyspark_ml_connect_pipeline_and_tuning_patterns.md) | Leakage-free `Pipeline`, `CrossValidator`, `vector_to_array`, Evaluators & `predict_batch_udf` |
| **Cheatsheet 04** | [04 — GPU XGBoost, TorchDistributor & DeepSpeed Guide](./cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md) | L4 GPU barrier rules, `SparkXGBClassifier`, `TorchDistributor`, DeepSpeed ZeRO-2 & `RayDP` |
| **Cheatsheet 05** | [05 — FinOps, DWS Flex Start, AQE & Teardown Checklist](./cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md) | DWS Flex Start, C4A Axion ARM64, AQE properties, safety gates & `teardown_lakehouse.py` |
| **Cheatsheet 06** | [06 — Complete `pyspark.mllib` to Spark 4.x `pyspark.ml` Migration](./cheatsheets/06_mllib_to_spark4_migration.md) | Exhaustive mapping from legacy RDD `pyspark.mllib` classes to Spark 4.x `pyspark.ml` |
| **Marp Slide Deck 01** | [Slide Deck 01 — Spark 4.x Connect, Lakehouse & Lightning Engine (`Modules 00–03`)](./slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | 12-slide presentation deck for Day 1 (`Modules 00–03`) |
| **Marp Slide Deck 02** | [Slide Deck 02 — Distributed GPU ML, Deep Learning & Arrow Inference (`Modules 04–05`)](./slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | 12-slide presentation deck for Day 2 (`Modules 04–05`) |
| **Marp Slide Deck 03** | [Slide Deck 03 — Multimodal GenAI, Safety Gates, MLOps & Agentic Spark (`Modules 06–07`)](./slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | 12-slide presentation deck for Day 3 (`Modules 06–07`) |

## 3. Pacing Schedules: 3-Day Intensive Delivery vs. 5-Day Deep-Dive Delivery

### 3.1 3-Day Intensive Workshop Schedule (`8 Hours / Day`)

| Day | Time Block | Module / Lesson Directory (`workshops/apache-spark-ml/`) | Primary Presentation & Lab Artifacts |
| :---: | :---: | :--- | :--- |
| **Day 1** | `09:00–10:00` | **Module 00:** Environment Compass & Pre-Flight (`00_setup_and_cloud_lakehouse_compass.ipynb`) | [Architecture 00](./architectures/00_gold_standard_workshop_blueprint.md), [Slide Deck 01](./slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) |
| **Day 1** | `10:00–12:30` | **Module 01:** `01_spark_connect_and_pipelines` (`01.1`–`01.4`: `01.1_spark_connect_and_serverless_architecture` .. `01.4_leakage_free_ml_pipelines_and_persistence`) | [Lecture 01](./lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md), [Architecture 01](./architectures/01_spark_connect_ml_and_catalyst_execution_topology.md) |
| **Day 1** | `13:30–15:30` | **Module 02:** `02_open_lakehouse_feature_engineering` (`02_open_lakehouse_and_feature_engineering`, `02.1`–`02.4`: `02.1_lakehouse_iceberg_wap_compaction_and_time_travel` .. `02.4_locality_sensitive_hashing_and_entity_dedup`) | [Lecture 02](./lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md), [Architecture 02](./architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md) |
| **Day 1** | `15:30–17:30` | **Module 03:** `03_lightning_engine_and_acceleration` (`03_lightning_engine_and_finops`, `03.1`–`03.3`: `03.1_lightning_engine_velox_and_nqe_qualification` .. `03.3_axion_arm_autotuning_and_spark_finops`) | [Lecture 03](./lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md), [Architecture 03](./architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md) |
| **Day 2** | `09:00–12:30` | **Module 04:** `04_distributed_ml_xgboost_and_als` (`04_distributed_classical_ml_and_xgboost`, `04.1`–`04.4`: `04.1_distributed_glm_tree_ensembles_and_survival` .. `04.4_mllib_rdd_to_dataframe_ml_migration`) | [Lecture 04](./lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md), [Slide Deck 02](./slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md), [Cheatsheet 06](./cheatsheets/06_mllib_to_spark4_migration.md) |
| **Day 2** | `13:30–17:30` | **Module 05:** `05_distributed_deep_learning_and_inference` (`05_distributed_deep_learning_and_ray`, `05.1`–`05.3`: `05.1_torch_distributor_ddp_on_serverless_gpus` .. `05.3_arrow_predict_batch_udf_and_model_cache`) | [Lecture 05](./lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md), [Architecture 05](./architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md) |
| **Day 3** | `09:00–12:30` | **Module 06:** `06_multimodal_genai_and_embeddings` (`06_multimodal_genai_and_safety_gates`, `06.1`–`06.3`: `06.1_spark4_variant_rag_dlp_and_model_armor` .. `06.3_spark_vs_bigquery_ai_and_bigframes`) | [Lecture 06](./lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md), [Slide Deck 03](./slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md), [Architecture 06](./architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md) |
| **Day 3** | `13:30–16:45` | **Module 07:** `07_enterprise_mlops_and_agentic_spark` (`07.1`–`07.4`: `07.1_structured_streaming_transformwithstate_and_feature_store` .. `07.4_capstone_adk_workflow_lakehouse_platform`) | [Lecture 07](./lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md), [Architecture 07](./architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md) |
| **Day 3** | `16:45–17:30` | **Deterministic Zero-Orphan Teardown & Retrospective:** Execute `teardown_lakehouse.py` and verify zero active cloud resources | [Infrastructure Runbook (`infra/README.md`)](./infra/README.md), [Cheatsheet 05](./cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md) |

### 3.2 5-Day Extended Deep-Dive Schedule (`6 Hours / Day` with Pair-Programming Sprints)

- **Day 1 (`Modules 00–01`):** Complete `00_setup_and_cloud_lakehouse_compass.ipynb`, run `infra/bootstrap_lakehouse.py`, and execute all 4 lessons in `01_spark_connect_and_pipelines` (`01.1`–`01.4`), including inspectable `.explain("formatted")` Catalyst plans and custom `Pipeline` persistence.
- **Day 2 (`Modules 02–03`):** Complete `02_open_lakehouse_feature_engineering` (`02.1`–`02.4`) and `03_lightning_engine_and_acceleration` (`03.1`–`03.3`), including live BigLake Iceberg v3 Puffin deletion vectors, WAP branching, `run-nqe-tool` qualification, and C4A Axion ARM64 FinOps benchmarks.
- **Day 3 (`Module 04`):** Deep dive into `04_distributed_ml_xgboost_and_als` (`04.1`–`04.4`), benchmarking `CrossValidator(parallelism=4)`, distributed L4 GPU `SparkXGBClassifier`, blocked `ALS` with `RankingEvaluator`, and migrating legacy `pyspark.mllib` jobs via [Cheatsheet 06](./cheatsheets/06_mllib_to_spark4_migration.md).
- **Day 4 (`Module 05`):** Deep dive into `05_distributed_deep_learning_and_inference` (`05.1`–`05.3`), provisioning DWS Flex Start L4 GPU clusters for `TorchDistributor` (`05.1`), DeepSpeed ZeRO-2 & Ray-on-Spark (`05.2`), and zero-copy `predict_batch_udf` + `ModelCache` (`05.3`), followed by an end-of-day GPU cluster teardown (`teardown_owner("m5_05_2")`).
- **Day 5 (`Modules 06–07` & Full Teardown):** Complete `06_multimodal_genai_and_embeddings` (`06.1`–`06.3`) and `07_enterprise_mlops_and_agentic_spark` (`07.1`–`07.4`), culminating in the Google ADK 2.x + Public Managed Spark MCP (`https://dataproc.googleapis.com/mcp`) autonomous lakehouse capstone and full post-class teardown (`teardown_lakehouse.py`).

## 4. Troubleshooting Matrix (Common Live-Delivery Failure Modes & Fixes)

Use this troubleshooting quick-reference table whenever a participant encounters an authentication, quota, runtime, or configuration error during lab execution.

| Symptom / Error Message | Root Cause | Immediate Remediation |
| :--- | :--- | :--- |
| **`SparkContext` / `df.rdd` AttributeError on Spark Connect** | Spark Connect (`SparkSession.builder.remote(...)`) decouples the client from the driver JVM and forbids `sc` / `.rdd` | Replace legacy RDD transforms with native `pyspark.sql.functions`, `vector_to_array`, or see [Cheatsheet 06](./cheatsheets/06_mllib_to_spark4_migration.md) |
| **`SparkXGBClassifier` or `TorchDistributor` fails at startup with Dynamic Allocation error** | Barrier execution (`RDDBarrier`) requires a fixed world size (`WORLD_SIZE`) across the training ring | Set `spark.dynamicAllocation.enabled=false` and `spark.task.resource.gpu.amount=1.0` (automatically enforced when `enable_l4_gpu=True`) |
| **`ZONE_RESOURCE_POOL_EXHAUSTED` when requesting `nvidia-l4` GPUs** | Regional L4 GPU capacity spike in primary region (`us-central1`) | Use `ensure_gce_gpu_cluster(..., dws_flex_start=True)` or `submit_serverless_batch(..., enable_l4_gpu=True)` which automatically cascades across `us-central1` $\rightarrow$ `us-east4` $\rightarrow$ `us-west1` $\rightarrow$ `us-east1` |
| **Dataproc Serverless Batch rejected with `Invalid batch_id` (`400 Bad Request`)** | Dataproc Serverless `batch_id` forbids uppercase letters and underscores (`_`) | Pass a lowercase alphanumeric + hyphen identifier (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`, e.g., `"spark-ml-l4-xgb-01"`) |
| **Vertex AI `GenerateContent` fails with `InvalidArgument: Cannot specify both model_armor_config and safety_settings`** | Vertex AI Gemini API rejects requests that mix `model_armor_config` with legacy `safety_settings` | Remove `safety_settings` from `GenerateContentConfig` whenever `model_armor_config` is attached (`06.1`), or call Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) directly |
| **BigLake Iceberg REST Catalog returns `403 PERMISSION_DENIED` or missing billing project** | Missing `header.x-goog-user-project` or `header.X-Iceberg-Access-Delegation=vended-credentials` on the catalog config | Use `ManagedSparkSession` (`spark_ml_lab/sessions.py`), which auto-injects both required BigLake REST catalog headers |
| **Public Managed Spark MCP (`https://dataproc.googleapis.com/mcp`) returns `403` on `tools/list`** | Caller principal lacks `roles/mcp.toolUser` or `x-goog-user-project` header | Grant `roles/mcp.toolUser` on `my-project-id` and verify ADC token generation with `google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])` (`07.3`) |

## 5. Deterministic Post-Class Teardown Protocol (`teardown_lakehouse.py`)

To guarantee **zero orphan cloud costs** at the conclusion of every workshop day (and at the end of Day 3 / Day 5), instructors and participants MUST run the owner-scoped teardown CLI (`workshops/apache-spark-ml/infra/teardown_lakehouse.py`).

### 5.1 Step-by-Step Teardown Commands

```bash
# Step 1: Dry-run inspection of all active tracked resources in .spark_ml_lab_state.json
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py --dry-run

# Step 2: (Optional mid-workshop) Tear down only a specific module/lesson owner_tag (e.g., Module 05 GCE GPU cluster)
workshops/apache-spark-ml/.venv/bin/python -c '
from spark_ml_lab.teardown import teardown_owner
print(teardown_owner("m5_05_2"))
'

# Step 3: Full deterministic teardown of all workshop sessions, batches, GCE GPU clusters, and online feature stores
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py

# Step 4: (If Terraform was applied manually in infra/) Destroy optional Terraform-managed resources
terraform -chdir=workshops/apache-spark-ml/infra destroy -auto-approve
```

### 5.2 Final Zero-Orphan Sign-Off Verification

1. Confirm that `workshops/apache-spark-ml/.spark_ml_lab_state.json` contains zero active entries (`"resources": []`).
2. Verify via the Google Cloud Console or `gcloud dataproc sessions list --region=us-central1` and `gcloud dataproc clusters list --region=us-central1` that zero interactive sessions or GCE L4 GPU clusters remain active.
3. Run the automated static quality gates (`python3 tools/check_notebooks.py workshops/apache-spark-ml`, `python3 tools/check_markdown.py workshops/apache-spark-ml`, `python3 tools/check_links.py workshops/apache-spark-ml`, and `python3 tools/check_retired_models.py workshops/apache-spark-ml`) to verify repository cleanliness.

## 6. Module-by-Module Pedagogical Delivery Notes & Live Lab Checkpoint Criteria (`22 Lessons + Compass`)

Use these per-module facilitation notes and checkpoint criteria during live classroom walk-throughs to validate participant progress before advancing to the next module.

### 6.1 Module 00 & Module 01 (`01_spark_connect_and_pipelines`)
- **Module 00 (`00_setup_and_cloud_lakehouse_compass.ipynb`):**
  - **Instructor Tip:** Have every participant run `verify_gcp_preflight()` and `get_spark_session()` first to verify their Google Cloud pre-flight config and whether tables resolve from Tier 1 (`project_lakehouse`), Tier 2 (`gs://lakehouse-public-data` / `bigquery-public-data`), or Tier 3 (`spark_ml_lab.synthetic_data`).
  - **Lab Checkpoint:** Participant prints the resolved `LabConfig` summary and confirms zero errors from `ManagedSparkSession` (`spark_ml_lab.sessions`).
- **Lesson `01.1` (`01.1_spark_connect_and_serverless_architecture`):**
  - **Instructor Tip:** Walk through the 4 phases of `.explain("formatted")` output (`== Parsed Logical Plan ==`, `== Analyzed Logical Plan ==`, `== Optimized Logical Plan ==`, `== Physical Plan ==`) and highlight `WholeStageCodegenExec` (`*`) stage markers.
  - **Lab Checkpoint:** `demo.py` verifies `PartitionedPredicatePushdown` and zero-copy Arrow transfer (`spark.sql.execution.arrow.pyspark.enabled=true`).
- **Lesson `01.2` (`01.2_distributed_linear_algebra_and_vector_types`):**
  - **Instructor Tip:** Walk through the two-thirds sparse crossover rule (`12` bytes per stored `(index, value)` entry vs. `8` bytes per dense slot, or `12 * nnz + 28 < 8 * d + 12` including object headers in Spark 4.2's `Vector.compressed`) before running the sparse vs. dense memory benchmark.
  - **Lab Checkpoint:** Participant converts between `VectorUDT` and `ArrayType(DoubleType())` using `vector_to_array` and `array_to_vector`.
- **Lesson `01.3` (`01.3_distributed_statistics_and_hypothesis_testing`):**
  - **Instructor Tip:** Emphasize why `Summarizer.metrics("mean", "variance", "count", "numNonZeros")` computes exact moments in one tree-aggregated pass instead of $N$ separate `.agg()` scans.
  - **Lab Checkpoint:** Participant interprets `Correlation.corr(..., "spearman")`, `ChiSquareTest`, and `KolmogorovSmirnovTest` $p$-values.
- **Lesson `01.4` (`01.4_leakage_free_ml_pipelines_and_persistence`):**
  - **Instructor Tip:** Show how `@try_remote_fit` keeps model weights inside the Spark Connect server (`RemoteModelRef`) and how `PipelineModel.write().overwrite().save(...)` persists language-neutral Parquet/JSON metadata.
  - **Lab Checkpoint:** Participant fits a leakage-free `Pipeline` (`VectorAssembler` $\rightarrow$ `StandardScaler` $\rightarrow$ `LogisticRegression`) and reloads the saved `PipelineModel`.

### 6.2 Module 02 (`02_open_lakehouse_feature_engineering`) & Module 03 (`03_lightning_engine_and_acceleration`)
- **Lesson `02.1` (`02.1_lakehouse_iceberg_wap_compaction_and_time_travel`):**
  - **Instructor Tip:** Contrast copy-on-write (`COW`) whole-file Parquet rewrites with Iceberg Format v3 merge-on-read (`MOR`) Puffin Roaring Bitmap deletion vectors, then walk through the Write-Audit-Publish (`WAP`) branch lifecycle.
- **Lesson `02.2` (`02.2_delta_lake_uniform_and_liquid_clustering`):**
  - **Instructor Tip:** Show how `delta.universalFormat.enabledFormats = 'iceberg'` allows BigQuery and Iceberg REST readers to query a Delta Lake 4.0 table with zero data duplication.
- **Lesson `02.3` (`02.3_bigquery_storage_api_and_spark_stored_procedures`) & Lesson `02.4` (`02.4_locality_sensitive_hashing_and_entity_dedup`):**
  - **Instructor Tip:** Demonstrate high-cardinality feature engineering (`FeatureHasher`, `Imputer`, `RFormula`, `PCA`) and how `BucketedRandomProjectionLSH` and `MinHashLSH` turn quadratic $O(N^2)$ all-pairs similarity joins into sub-quadratic hash-bucket joins (`approxSimilarityJoin`).
- **Lesson `03.1` (`03.1_lightning_engine_velox_and_nqe_qualification`):**
  - **Instructor Tip:** Show how `run-nqe-tool` pinpoints `VeloxToRow` fallback boundaries caused by opaque Python `@udf` functions, and refactor them into native Spark SQL expressions offloaded to Meta Velox C++ (`spark.dataproc.lightningEngine.runtime=native`).
- **Lesson `03.2` (`03.2_aqe_skew_mitigation_and_shuffle_tuning`) & Lesson `03.3` (`03.3_axion_arm_autotuning_and_spark_finops`):**
  - **Instructor Tip:** Walk through AQE skew-join splitting (`skewedPartitionFactor=5`) and compare `c4a-standard-4` (Google Axion ARM64 + `hyperdisk-balanced`) throughput per USD against x86 baselines.

### 6.3 Module 04 (`04_distributed_ml_xgboost_and_als`) & Module 05 (`05_distributed_deep_learning_and_inference`)
- **Lesson `04.1` (`04.1_distributed_glm_tree_ensembles_and_survival`):**
  - **Instructor Tip:** Highlight why placing the entire `Pipeline` inside `CrossValidator(estimator=pipeline, parallelism=4)` prevents validation fold leakage while achieving $4\times$ tuning concurrency.
- **Lesson `04.2` (`04.2_xgboost_on_spark_gpu_and_hyperparameter_search`):**
  - **Instructor Tip:** Explain why `spark.dynamicAllocation.enabled=false` is mandatory for Rabit ring AllReduce over NVIDIA L4 GPUs (`tree_method="hist"`, `device="cuda"`).
- **Lesson `04.3` (`04.3_als_recommenders_clustering_and_frequent_patterns`) & Lesson `04.4` (`04.4_mllib_rdd_to_dataframe_ml_migration`):**
  - **Instructor Tip:** Pair `ALS(coldStartStrategy="drop")` with `RankingEvaluator(metricName="ndcgAtK")`, and use [Cheatsheet 06](./cheatsheets/06_mllib_to_spark4_migration.md) to verify mathematical parity (`np.allclose`) between legacy `pyspark.mllib` and Spark 4.x `pyspark.ml`.
- **Lesson `05.1` (`05.1_torch_distributor_ddp_on_serverless_gpus`) & Lesson `05.2` (`05.2_multinode_deepspeed_and_ray_on_spark`):**
  - **Instructor Tip:** Walk through `TorchDistributor` barrier gang scheduling, verify the DeepSpeed ZeRO-2 memory sizing rule ($16\Psi \rightarrow (2 + 14/N_g)\Psi$ bytes, or `13.50 GB` per GPU for `1.5B` parameters across `2` L4 GPUs) on DWS Flex Start `3.0-ml-ubuntu24` L4 GPU clusters (`ensure_gce_gpu_cluster`), and run `RayDP` distributed ASHA hyperparameter tuning.
- **Lesson `05.3` (`05.3_arrow_predict_batch_udf_and_model_cache`):**
  - **Instructor Tip:** Emphasize how `predict_batch_udf` + process-level `ModelCache` loads PyTorch/ONNX weights once per worker (`O(1)`) and scores zero-copy Arrow `RecordBatch` tensors.

### 6.4 Module 06 (`06_multimodal_genai_and_embeddings`) & Module 07 (`07_enterprise_mlops_and_agentic_spark`)
- **Lesson `06.1` (`06.1_spark4_variant_rag_dlp_and_model_armor`):**
  - **Instructor Tip:** Show how `parse_json` + `variant_get` extracts schema-drifting telemetry into binary `VARIANT` columns, and enforce the non-negotiable enterprise safety sequence: **Cloud DLP de-identification runs FIRST**, followed by **Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) SECOND**, prior to calling `gemini-3.8-flash`.
- **Lesson `06.2` (`06.2_multimodal_embeddings_and_vector_search`) & Lesson `06.3` (`06.3_spark_vs_bigquery_ai_and_bigframes`):**
  - **Instructor Tip:** Combine `gemini-embedding-2` LSH retrieval with TF-IDF lexical retrieval via Reciprocal Rank Fusion (`RRF`), then compare distributed Spark batch GenAI enrichment against BigQuery `AI.GENERATE_TABLE` and `BigFrames`.
- **Lesson `07.1` (`07.1_structured_streaming_transformwithstate_and_feature_store`) & Lesson `07.2` (`07.2_vertex_ai_pipelines_drift_and_champion_challenger`):**
  - **Instructor Tip:** Trace how watermarked Structured Streaming updates BigLake Iceberg tables and syncs to Vertex AI `FeatureOnlineStore`, and show how Population Stability Index ($\text{PSI} \ge 0.25$) triggers the 4-stage KFP v2 retraining pipeline.
- **Lesson `07.3` (`07.3_managed_spark_mcp_and_autonomous_agent`) & Lesson `07.4` (`07.4_capstone_adk_workflow_lakehouse_platform`):**
  - **Instructor Tip:** Demonstrate live JSON-RPC tool discovery against the public Google-hosted **Managed Spark MCP (`https://dataproc.googleapis.com/mcp`)** and **BigQuery MCP (`https://bigquery.googleapis.com/mcp`)**, then run the Google ADK 2.x multi-agent autonomous SRE & FinOps capstone loop before executing final workshop teardown (`teardown_lakehouse.py`).

### Teaching the Math

Keep live classroom math anchored on operational decisions rather than multi-step chalkboard proofs:

1. **Lead with Intuition, Knobs, and Python:** Introduce each estimator or engine rule through three questions—*what it does*, *what breaks in production*, and *which Spark knob controls the trade-off*—followed by a 1–5 line Python/NumPy expression (`use_sparse = 12 * nnz + 28 < 8 * d + 12`, `zero2_gb = (2 + 14 / n_gpus) * psi_b`, `rrf = sum(1 / (60 + r) for r in ranks)`).
2. **Highlight Misleading Defaults Explicitly:** Call out `TargetEncoder(smoothing=0.0)` without internal cross-fitting (`01.4`), Spark 4.x default ANSI fallback under Lightning Engine NQE (`03.1`), `coalescePartitions.parallelismFirst=true` overriding `64 MB` advisory coalescing (`03.2`), the `4,096`-feature cap on `GeneralizedLinearRegression` IRLS (`04.1`), `IsotonicRegression` overfitting below `~1,000` rows (`04.2`), and `ALS(coldStartStrategy="nan")` poisoning fold metrics (`04.3`).
3. **Route Deep Derivations to `learning/00-math-for-ai/`:** Point participants who want full derivations or self-contained NumPy experiments to the [Math Concept Index (`concept_index.md`)](../../learning/00-math-for-ai/concept_index.md), its `Going Deeper Notes` appendix ([Weibull AFT right-censoring](../../learning/00-math-for-ai/concept_index.md#weibull-aft-and-right-censoring), [ALS-WR implicit feedback](../../learning/00-math-for-ai/concept_index.md#als-wr-and-implicit-feedback), [OWL-QN orthant clipping](../../learning/00-math-for-ai/concept_index.md#owl-qn-orthant-clipping)), and the nine foundation notebooks in [`learning/00-math-for-ai/`](../../learning/00-math-for-ai/README.md).

## 7. Instructor Live Presentation & Marp Slide Deck Rendering Commands

The 3 Marp slide decks in `workshops/apache-spark-ml/slides/` can be previewed directly inside VS Code via the Marp extension or rendered to HTML/PDF for classroom projection:

```bash
# Render all 3 Marp slide decks to self-contained HTML presentation files
npx @marp-team/marp-cli@latest workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md --html
npx @marp-team/marp-cli@latest workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md --html
npx @marp-team/marp-cli@latest workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md --html
```

## 8. Official Google Cloud & Apache Spark 4.x Instructor References

- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Google Cloud Managed Service for Apache Spark Documentation](https://docs.cloud.google.com/dataproc-serverless/docs/overview)
- [Google Cloud BigLake Iceberg & Public Lakehouse Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Google Cloud Managed Service for Apache Spark MCP Server Reference](https://docs.cloud.google.com/dataproc-serverless/docs/reference/mcp/overview)


