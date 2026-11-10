# Apache Spark 4.x & Google Cloud Open Lakehouse — Reference Cheatsheets

Production quick-reference sheets for the **Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering** workshop ([`../README.md`](../README.md) | [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)). Every pattern targets **Google Cloud Managed Service for Apache Spark** (`ManagedSparkSession` over gRPC Spark Connect, Serverless Spark Batches, and NVIDIA L4 GPU runtimes) backed by **BigLake Iceberg REST Catalogs** (`CREDENTIAL_MODE_VENDED_CREDENTIALS`) and **BigQuery Storage Read/Write APIs**.

## Cheatsheet Index

| # | Cheatsheet File | Primary Focus | Target Modules |
| :---: | :--- | :--- | :---: |
| **01** | [`01_managed_spark_runtime_and_lightning_matrix.md`](./01_managed_spark_runtime_and_lightning_matrix.md) | Managed Spark Runtimes (`3.0` / Spark `4.1.2`, `2.3` Lightning Engine NQE, `3.0-ml-ubuntu24` GCE L4 GPU), Spark Connect gRPC vs. Serverless Batches | Modules `00`, `01`, `03` |
| **02** | [`02_biglake_iceberg_v3_and_delta_uniform_reference.md`](./02_biglake_iceberg_v3_and_delta_uniform_reference.md) | BigLake Iceberg REST Catalog (`vended-credentials`), Iceberg v2/v3 DDL, WAP branching, `.snapshots` time travel, Puffin Deletion Vectors & Delta Lake `UniForm` | Module `02` |
| **03** | [`03_pyspark_ml_connect_pipeline_and_tuning_patterns.md`](./03_pyspark_ml_connect_pipeline_and_tuning_patterns.md) | Leakage-free `pyspark.ml` Connect `Pipeline` (`@try_remote_fit`), `TargetEncoder`, `Imputer`, `vector_to_array`, `CrossValidator`, & Arrow `predict_batch_udf` | Modules `01`, `02`, `04`, `05` |
| **04** | [`04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](./04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md) | `SparkXGBClassifier` / `SparkXGBRegressor` on L4 GPUs (`dynamicAllocation=false`), `TorchDistributor`, `DeepspeedTorchDistributor` ZeRO-2, Ray-on-Spark & `venv-pack` | Modules `04`, `05` |
| **05** | [`05_finops_dws_flex_start_aqe_and_teardown_checklist.md`](./05_finops_dws_flex_start_aqe_and_teardown_checklist.md) | Adaptive Query Execution (AQE), C4A Axion ARM, Dynamic Workload Scheduler (DWS) Flex Start, DLP/Model Armor/MCP endpoints & owner-scoped ledger teardown | Modules `03`, `06`, `07` |
| **06** | [`06_mllib_to_spark4_migration.md`](./06_mllib_to_spark4_migration.md) | Legacy RDD `pyspark.mllib` to Spark 4.x DataFrame `pyspark.ml` Connect & Serverless Batch migration mapping (**complete official `pyspark.mllib` & migration reference catalog**) | Module `04.4` & Legacy Audits |

## Quick Navigation & Related Reference Hubs

- [Workshop Curriculum Overview (`../README.md`)](../README.md)
- [Instructor Delivery Runbook (`../INSTRUCTOR_GUIDE.md`)](../INSTRUCTOR_GUIDE.md)
- [Cloud Setup & Open Lakehouse Compass (`../00_setup_and_cloud_lakehouse_compass.ipynb`)](../00_setup_and_cloud_lakehouse_compass.ipynb)
- [Terraform & Lakehouse Bootstrap Runbook (`../infra/README.md`)](../infra/README.md)
- [Architecture Blueprint 00 — Gold Standard Workshop Topology (`../architectures/00_gold_standard_workshop_blueprint.md`)](../architectures/00_gold_standard_workshop_blueprint.md)
- [Architecture Blueprint 01 — Spark Connect ML & Catalyst (`../architectures/01_spark_connect_ml_and_catalyst_execution_topology.md`)](../architectures/01_spark_connect_ml_and_catalyst_execution_topology.md)
- [Architecture Blueprint 02 — Borderless Lakehouse Iceberg & Delta (`../architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md`)](../architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md)
- [Architecture Blueprint 03 — Lightning Engine & Axion FinOps (`../architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md`)](../architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md)
- [Architecture Blueprint 04 — Distributed GPU XGBoost & Blocked ALS (`../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md`)](../architectures/04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md)
- [Architecture Blueprint 05 — Gang-Scheduled DDP, DeepSpeed & Arrow (`../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md`)](../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)
- [Architecture Blueprint 06 — VariantType RAG, DLP, Model Armor & Gemini (`../architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md`)](../architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md)
- [Architecture Blueprint 07 — Stateful Streaming, Feature Store, KFP & ADK (`../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md`)](../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md)

## Official External Documentation Portals

- [Google Cloud Managed Service for Apache Spark Documentation](https://docs.cloud.google.com/dataproc-serverless/docs/overview)
- [Google Cloud BigLake Iceberg REST Catalog Documentation](https://docs.cloud.google.com/lakehouse/docs/iceberg-rest-catalog)
- [Google Cloud Public Lakehouse Datasets (`lakehouse-public-data`)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
