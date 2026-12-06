# Module 01: Lakehouse Foundations and Storage Physics

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Mode:** `LIVE-CORE` (co-located writable `us-central1` spine + read-only `US` Borderless Lakehouse Public Datasets)
**Navigation:** [Workshop Home](../README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Lecture 01](../lectures/01_lakehouse_foundations_and_storage_physics.md) | [ADR 01](../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Official References](../references/README.md)

Every downstream governance, federation, streaming, and AI decision in a Google Cloud Lakehouse inherits the physics of the storage layer underneath it. This module builds an L100-to-L400 mental model from the five Google Cloud Lakehouse archetypes and regional Apache Iceberg REST catalog endpoints down to Cloud Storage Hierarchical Namespace (HNS), Managed Folders, Rapid Cache, BigQuery Capacitor compression economics, native `RANGE` temporal tables, Iceberg v3 `.puffin` binary deletion vectors, automatic table management, nested `table-rules`, and Delta Lake 4.0 UniForm interoperability.

## Learning Outcomes

1. Select among the five Google Cloud Lakehouse archetypes (and explain how Apache Hudi and legacy GCE Dataproc YARN compare) using workload read/write concurrency, credential vending, and disaster recovery criteria.
2. Design a single-region `us-central1` Cloud Storage foundation combining Hierarchical Namespace (HNS), Uniform Bucket-Level Access (UBLA), Managed Folders, Rapid Cache (formerly Anywhere Cache), Autoclass, Bucket Lock (WORM), Dual-Region Turbo Replication, and Storage Insights.
3. Quantify BigQuery Capacitor `LOGICAL` versus `PHYSICAL` active storage billing with Time Travel and Fail-Safe overhead (**Formula #1**), model the `10 MiB` per-referenced-table minimum query charge (**Formula #5**), author temporal SCD Type 2 queries using `RANGE<DATE>` (`RANGE_INTERSECT`, `RANGE_SESSIONIZE`, `GAP_FILL`), and diagnose dual-location `US` versus `us-central1` join crashes (**Break-It #1**).
4. Configure Apache Iceberg v2/v3 tables with `.puffin` binary deletion vectors (**Formula #3**), `VARIANT` semi-structured fields, `geospatial` columns, Lakehouse `table-options` auto-compaction and snapshot garbage collection, nested `table-rules` security containment, read-only `US` public datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`), Delta 4.0 UniForm, and BigLake Object Tables—and diagnose small-file planning storms (**Break-It #2**).

## Module Topology

```mermaid
flowchart LR
    L11["01.1 Five Archetypes<br/>& Regional REST Endpoints"] --> L12["01.2 GCS Physics<br/>HNS, Managed Folders,<br/>Rapid Cache & WORM"]
    L12 --> L13["01.3 BigQuery Capacitor,<br/>Billing & RANGE SCD2<br/>(Break-It #1)"]
    L13 --> L14["01.4 Iceberg v3, Options,<br/>Rules, Public Datasets & Delta<br/>(Break-It #2)"]
    L14 --> Next["Module 02<br/>Hierarchy, IAM, FinOps & Zero Trust"]
```

## Lesson Bundle Index

All four lessons are tagged `LIVE-CORE` and execute in the workshop's JVM-free Python 3.12 `uv` environment (`lakehouse_lab/`) with zero local Spark JVM requirement. Every lesson ships a `README.md`, five-badge `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py`, `demo.sql`, `exercise.sql`, and `solution.sql`.

| Lesson | Core Engineering Focus | Exec Tag | Break-It Lab | Interactive Notebook |
| :--- | :--- | :---: | :---: | :--- |
| **[01.1 — Five Archetypes, Decision Matrix & Regional Endpoints](01.1_five_archetypes_decision_matrix_and_regional_endpoints/README.md)** | Five GCP Lakehouse archetypes, Apache Hudi & Legacy GCE Dataproc / Apigee / DAK / OLTP comparison rows, 7-Dimension Spine, regional Iceberg REST endpoints (`biglake.{region}.rep.googleapis.com`), quotas & release notes | `LIVE-CORE` | — | [`demo.ipynb`](01.1_five_archetypes_decision_matrix_and_regional_endpoints/demo.ipynb) |
| **[01.2 — GCS Physics: HNS, Managed Folders, Rapid Cache & WORM](01.2_gcs_physics_hns_managed_folders_rapid_cache_and_worm/README.md)** | Hierarchical Namespace atomic renames, Managed Folders (UBLA required; flat & HNS), Rapid Cache zonal SSD acceleration, Autoclass, Bucket Lock (WORM), Dual-Region Turbo Replication, Storage Insights, catalog lifecycle | `LIVE-CORE` | — | [`demo.ipynb`](01.2_gcs_physics_hns_managed_folders_rapid_cache_and_worm/demo.ipynb) |
| **[01.3 — BigQuery Capacitor, Billing, RANGE SCD2 & Co-Location](01.3_bigquery_capacitor_billing_range_scd2_and_colocation/README.md)** | Capacitor/Colossus encoding, `LOGICAL` vs. `PHYSICAL` storage billing (Formula #1) & `10 MiB`/table floor (Formula #5), `RANGE<DATE>` SCD2 (`RANGE_INTERSECT`, `RANGE_SESSIONIZE`, `GAP_FILL`), namespace & DML lifecycle | `LIVE-CORE` | **#1** | [`demo.ipynb`](01.3_bigquery_capacitor_billing_range_scd2_and_colocation/demo.ipynb) |
| **[01.4 — Iceberg v3, Table Options, Rules, Public Datasets & Delta](01.4_iceberg_v3_table_options_rules_public_datasets_and_delta/README.md)** | Iceberg v2/v3 `.puffin` binary deletion vectors (Formula #3), `VARIANT` & `geospatial`, `table-options` auto-compaction/GC & WAP tag/branch skip, `table-rules` nested paths, `US` public datasets (`rest.auth.type` split), `64` live small files + `100k` curve, Delta 4.0 UniForm, Object Tables | `LIVE-CORE` | **#2** | [`demo.ipynb`](01.4_iceberg_v3_table_options_rules_public_datasets_and_delta/demo.ipynb) |

## Seven-Dimension Spine Coverage

Module `01` anchors the storage and format decisions across four implementation styles before Modules `02` and `03` layer IAM and organizational boundaries on top.

| Dimension | Module `01` Focus |
| :--- | :--- |
| **1. Medallion Tiering** | Physical bucket/dataset placement vs. GCS Managed Folders (`bronze/`, `silver/`, `gold/`) vs. Iceberg WAP branches and tags |
| **3. Compute & Storage Billing** | BigQuery `LOGICAL` vs. `PHYSICAL` active storage break-even (`Formula #1`), `10 MiB`/table minimum query floor (`Formula #5`), caller billing via `x-goog-user-project` |
| **4. Dev / QA / Prod Promotion** | Iceberg snapshot pointers and WAP branches vs. physical table copies, plus the auto-GC pause triggered by retained branches/tags |
| **5. Sharing & Borderless Access** | Read-only `US` Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) with `X-Iceberg-Access-Delegation: vended-credentials` |

## Companion Reference Material

- **Textbook Chapter:** [Lecture 01 — Lakehouse Foundations and Storage Physics](../lectures/01_lakehouse_foundations_and_storage_physics.md)
- **Architecture Decision Record:** [ADR 01 — Storage Formats, Cloud Storage Physics, and Dual-Location Topology](../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md)
- **Math Intuition & Primitives:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)
- **Official Portal Entry:** [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs) · [Lakehouse Introduction](https://docs.cloud.google.com/lakehouse/docs/introduction) · [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)

## Offline Verification Quickstart

Inspect all four lesson execution plans and static SQL guardrail verdicts without GCP credentials from the workshop root:

```bash
uv run python 01_lakehouse_foundations_and_storage_physics/01.1_five_archetypes_decision_matrix_and_regional_endpoints/demo.py --print-plan
uv run python 01_lakehouse_foundations_and_storage_physics/01.2_gcs_physics_hns_managed_folders_rapid_cache_and_worm/demo.py --print-plan
uv run python 01_lakehouse_foundations_and_storage_physics/01.3_bigquery_capacitor_billing_range_scd2_and_colocation/demo.py --print-plan
uv run python 01_lakehouse_foundations_and_storage_physics/01.4_iceberg_v3_table_options_rules_public_datasets_and_delta/demo.py --print-plan
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
