# Module 08 — Lakehouse Migration & Zero-Downtime Cutover

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 08](../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) · [ADR 08](../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) · [Lectures Hub](../lectures/README.md) · [Architectures Hub](../architectures/README.md) · [Official References](../references/README.md)

Moving petabyte-scale warehouses and open-table lakes onto Google Cloud without halting BI dashboards, downstream ML jobs, or operational SLAs requires treating migration as a staged engineering pipeline rather than a weekend dump-and-load. Module `08` walks through all four stages of a zero-downtime Lakehouse migration: workload assessment and automated SQL translation with cryptographic parity validation (`08.1`), Dataflow Managed I/O CDC (`ICEBERG_CDC` and `DELTA_LAKE_CDC`), declarative Apache Beam YAML batch registration (`IcebergAddFiles` vs. `CopyFilesToGCS`), and metadata-only `register-table` adoption (`08.2`), on-premises Hadoop/HDFS/Hive and multi-cloud bulk ingestion through the Lakehouse Hive catalog endpoint, Storage Transfer Service (`tsop-agent` + event-driven queues), BigQuery Data Transfer Service (DTS), and Dataproc Metastore migration (`08.3`), and production cutover playbooks paired with the deterministic Egress vs. Lakehouse Cache break-even calculator (`08.4`).

> [!IMPORTANT]
> **Dual-Location, Co-Location & JVM-Free Discipline:** All writable destination tables, Lakehouse Iceberg REST catalogs (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`), Dataflow pipelines, staging Cloud Storage buckets, and parity check views run in **`us-central1`**. Read-only Borderless Lakehouse Public Datasets reside in **`US`** and are never joined across locations against `us-central1` tables. Every Python script in this module runs inside the JVM-free Python 3.12 `uv` environment with zero local Spark masters and a `50 MiB` (`52_428_800` B) BigQuery `maximum_bytes_billed` guardrail floor (`100 MiB` default).

## End-to-End Migration & Zero-Downtime Cutover Topology

The diagram traces how legacy warehouses, external Iceberg/Delta lakes, and on-premises Hadoop/Hive estates flow through discovery, staging, continuous CDC, parity verification, and atomic consumer cutover into `us-central1` Lakehouse storage.

```mermaid
flowchart LR
    subgraph Sources["Source Estates"]
        DW["Legacy Warehouses<br/>(Snowflake / Redshift / Teradata)"]
        DL["External Cloud Lakes<br/>(Databricks / S3 Parquet /<br/>Iceberg IRC / Fabric OneLake)"]
        HDP["On-Prem Hadoop & Hive<br/>(HDFS / Cloudera / Ranger /<br/>Dataproc Metastore)"]
    end

    subgraph Assess["Stage 1: Assess & Translate"]
        SQLT["Migration Assessment &<br/>Batch / Interactive SQL Translator"]
        MCP["Migration Workflow &<br/>IAM / Ranger Policy Mapping"]
    end

    subgraph Move["Stage 2: Bulk Seed & Continuous CDC"]
        STS["Storage Transfer Service<br/>(Agentless S3/Azure · tsop-agent HDFS<br/>+ Event-Driven SQS / Event Grid)"]
        DTS["BigQuery DTS &<br/>Cross-Cloud Transfer"]
        DF["Dataflow Managed I/O & Beam YAML<br/>(IcebergAddFiles · CopyFilesToGCS<br/>ICEBERG_CDC · DELTA_LAKE_CDC)"]
        REG["register-table &<br/>Metastore Migration CLI"]
    end

    subgraph Target["Stage 3: us-central1 Lakehouse Target"]
        GCS["Cloud Storage HNS + UBLA<br/>(gs:// Staging & Warehouse)"]
        IRC["Lakehouse Iceberg REST Catalog<br/>(P.C.N.T + Credential Vending)"]
        HIVE["Lakehouse Hive Catalog Endpoint<br/>(Parquet / ORC / Avro / Delta)"]
        BQ["BigQuery Native &<br/>Managed Iceberg Tables"]
    end

    subgraph Cutover["Stage 4: Parity & Atomic Cutover"]
        PAR["Row, Hash (BIT_XOR) &<br/>Aggregate Parity Gates"]
        SW["Shadow Reads -> Atomic View Flip<br/>& Rollback Playbook"]
    end

    DW --> SQLT
    DW --> DTS
    DL --> STS
    DL --> DF
    HDP --> STS
    HDP --> REG
    HDP --> MCP
    STS --> GCS
    GCS --> DF
    GCS --> REG
    DF --> IRC
    REG --> IRC
    REG --> HIVE
    DTS --> BQ
    IRC --> PAR
    HIVE --> PAR
    BQ --> PAR
    SQLT --> PAR
    PAR --> SW
```

## Lesson Progression

Two lessons (`08.1`, `08.4`) carry `LIVE-CORE` and execute parity queries and Formula `#4` TCO models directly against seeded `us-central1` tables; `08.2` carries `LIVE-OPT-IN` because Dataflow CDC and Beam YAML jobs provision billable workers; and `08.3` carries `LIVE-EXTERNAL` because Storage Transfer Service agent pools, AWS SQS / Azure Event Grid queues, and on-premises HDFS/Cloudera sources require external environments.

| Lesson | Directory & Links | Exec Tag | Break-It | Core Production Artifacts & Topics |
| :---: | :--- | :---: | :---: | :--- |
| **08.1** | [`08.1_migration_assessment_sql_translator_and_parity_validation`](./08.1_migration_assessment_sql_translator_and_parity_validation/README.md) · [Notebook](./08.1_migration_assessment_sql_translator_and_parity_validation/demo.ipynb) | `LIVE-CORE` | — | Migration assessment complexity scoring, Batch & Interactive SQL Translator (Databricks, Snowflake, Hive, Redshift, Teradata), Migration MCP awareness, row-count, `FARM_FINGERPRINT` + `BIT_XOR` hash, schema, and aggregate parity SQL with BigQuery `10 MiB`/table billing floor awareness |
| **08.2** | [`08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table`](./08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/README.md) · [Notebook](./08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/demo.ipynb) | `LIVE-OPT-IN` | **#13** | Dataflow `Managed.ICEBERG_CDC` & `Managed.DELTA_LAKE_CDC` (Beam `2.77.0+`, `merge-on-read`, `equality_columns`), declarative Job Builder [`beam_pipeline.yaml`](./08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/beam_pipeline.yaml) (`IcebergAddFiles` in-place GCS Parquet vs. `CopyFilesToGCS`), `ReadFromDeltaLake`, and `register-table` (`roles/biglake.admin`) |
| **08.3** | [`08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts`](./08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts/README.md) · [Notebook](./08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts/demo.ipynb) | `LIVE-EXTERNAL` | **#14** | On-prem Hadoop/HDFS/Hive/Cloudera migration, Lakehouse Hive Catalog Endpoint (formats, types, limitations), Storage Transfer Service (`tsop-agent` pools, Kerberos, throttling, event-driven S3 SQS / Azure Event Grid), BigQuery DTS & Cross-Cloud Transfer, Dataproc Metastore migration, external metastore migration, IAM/Ranger policy translation |
| **08.4** | [`08.4_platform_cutover_blueprints_and_egress_tco_calculator`](./08.4_platform_cutover_blueprints_and_egress_tco_calculator/README.md) · [Notebook](./08.4_platform_cutover_blueprints_and_egress_tco_calculator/demo.ipynb) | `LIVE-CORE` | — | End-to-end cutover blueprints (Databricks, AWS, Snowflake, Microsoft Fabric + concise Legacy GCE Dataproc YARN migration-source comparison row), dual-write, shadow reads, checksum gates, rollback playbooks, and Egress vs. Lakehouse Cache hit-rate break-even calculator (Formula `#4`) |

## Break-It Labs `#13` and `#14`

Two realistic migration incidents are isolated and repaired with reproducible Python guards and tagged notebook cells:

1. **Break-It `#13` (Lesson `08.2` — `DELTA_LAKE_CDC` Amazon S3 Rejection & Schema-Evolution Drift):** Pointing Dataflow `Managed.DELTA_LAKE_CDC` directly at an `s3://` Delta table or requesting streaming mode fails immediately because `DELTA_LAKE_CDC` runs in **batch mode only** against **Cloud Storage (`gs://`)** paths with `delta.enableChangeDataFeed=true`. In addition, neither `ICEBERG_CDC` nor `DELTA_LAKE_CDC` auto-evolves schemas, so an unapplied upstream column addition halts CDC until staged through Storage Transfer Service and applied explicitly via target DDL first.
2. **Break-It `#14` (Lesson `08.3` — Storage Transfer Service Event-Driven Deletion Gap):** Configuring near-real-time event-driven transfers from Amazon S3 (SQS) or Azure Blob/ADLS Gen2 (Event Grid + Storage Queues) syncs object creations and overwrites without expensive bucket listings, yet **never propagates source object deletions**. Deleted source partitions linger as phantom rows in Cloud Storage (and break GDPR erasure and parity checksums) until paired with a periodic full-listing reconciliation sweep (`delete_objects_unique_in_sink` gated behind a safety threshold).

## Running Module `08` Offline & Live

Every lesson script supports `--print-plan` (alias `--dry-run`) at `\$0` with zero cloud credentials and `--sql-dry-run` for a free live BigQuery byte estimate.

```bash
# Offline plan & static SQL / Beam YAML contract checks ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.1_migration_assessment_sql_translator_and_parity_validation/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.4_platform_cutover_blueprints_and_egress_tco_calculator/demo.py --print-plan

# Offline Apache Beam YAML verification covering both 05.2 and 08.2 pipelines
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/pytest -p no:cacheprovider \
  workshops/gcp-lakehouse-architecture/tests/test_beam_yaml_artifacts.py -q
```

## Companion Hubs & Math Intuition Bridges

- **Deep Reading:** [Lecture 08 — Lakehouse Migration & Zero-Downtime Cutover](../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) and [ADR 08 — Zero-Downtime CDC Migration & Cutover Decisions](../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md)
- **Preceding Module:** [Module 07 — Borderless Cross-Cloud Lakehouse Federation](../07_borderless_cross_cloud_lakehouse_federation/README.md) (decide whether to federate in place before migrating!)
- **Math Intuition Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), [Hashing and Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## Official Documentation References

- [Register an existing Apache Iceberg table in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/register-table)
- [Import Apache Parquet files into Lakehouse](https://docs.cloud.google.com/lakehouse/docs/import-parquet-tables)
- [Import external Apache Iceberg tables into Lakehouse](https://docs.cloud.google.com/lakehouse/docs/import-iceberg-tables)
- [Import Delta Lake tables into Lakehouse](https://docs.cloud.google.com/lakehouse/docs/import-delta-lake-tables)
- [Migrate Apache Iceberg tables with CDC via Dataflow](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc)
- [Migrate Delta Lake tables with CDC via Dataflow](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc)
- [Migrate from Dataproc Metastore to Lakehouse runtime catalog](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore)
- [Migrate from an external metastore to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration)
- [About the Lakehouse Hive catalog endpoint for Spark](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore)
- [Use the Lakehouse Hive catalog endpoint with Spark](https://docs.cloud.google.com/lakehouse/docs/use-spark-hive-metastore)
- [Supported formats and data types on the Lakehouse Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/spark-hive-formats-types)
- [Limitations of the Lakehouse Hive catalog endpoint](https://docs.cloud.google.com/lakehouse/docs/spark-hive-limitations)
- [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg) · [Dataflow Job Builder YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml) · [Storage Transfer Service overview](https://docs.cloud.google.com/storage-transfer/docs/overview) · [Delta Lake Change Data Feed](https://docs.delta.io/delta-change-data-feed)

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
