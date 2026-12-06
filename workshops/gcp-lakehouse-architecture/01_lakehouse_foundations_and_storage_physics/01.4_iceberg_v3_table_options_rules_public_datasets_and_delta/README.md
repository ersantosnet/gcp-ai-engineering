# Lesson 01.4: Apache Iceberg v3, Table Options, Rules, Public Datasets, and Delta 4.0 (Break-It #2)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Break-It Lab:** `#2` (Small-File Planning Storm, WAP Auto-GC Pause & Namespace-Escape Rejection)
**Module:** [Module 01 — Lakehouse Foundations and Storage Physics](../README.md) | **Lecture:** [Lecture 01](../../lectures/01_lakehouse_foundations_and_storage_physics.md) | **ADR:** [ADR 01](../../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | **Notebook:** [`demo.ipynb`](./demo.ipynb)

An open Lakehouse lives or dies on **metadata hygiene**. Apache Iceberg eliminates slow object-store directory listings through immutable snapshots and Avro manifests, yet uncompacted streaming micro-batches, unmanaged positional delete files, forgotten Write-Audit-Publish (WAP) tags, and misconfigured storage paths still cripple query latency or leak multi-tenant data. In this lesson you dissect Iceberg v2 versus v3 (`.puffin` binary deletion vectors, `VARIANT`, `geospatial`, **Formula #3**), configure declarative Lakehouse `table-options` and nested `table-rules`, inspect the read-only **`US` Borderless Lakehouse Public Datasets** (handling the Spark `rest.auth.type` client split), benchmark **`64` real uncompacted Parquet files** alongside the analytical **`100,000`-file planning curve** (**Break-It #2**), and bridge **Delta Lake 4.0 UniForm** and **BigLake Object Tables**.

## 🧠 Intuition First

Suppose you need to strike `20` invalid lines out of a `500`-page printed reference manual:

- **Copy-on-Write (CoW):** Whenever even one line changes on a chapter, you reprint the **entire 50-page chapter** from scratch. Readers enjoy crisp pages with zero notes in the margins, but frequent single-line edits waste tons of paper (write amplification).
- **Iceberg v2 Merge-on-Read (MoR):** Instead of reprinting, you slip separate loose-leaf errata sheets (`positional` or `equality` delete files) inside the binder after every edit. Writing is instant, yet after 100 edits a reader has to cross-check 100 loose sheets while reading every page (read amplification).
- **Iceberg v3 `.puffin` Binary Deletion Vectors (DV):** You attach **at most one tiny perforated punch-card** (a compressed 64-bit Roaring bitmap stored inside a `.puffin` blob) per data file per snapshot. Checking whether row `4,102` was deleted becomes a single CPU bitmask check in L1 cache—giving fast writes **and** fast vectorized reads!

And what is the **small-file problem**? Splitting that same `500`-page manual into `100,000` individual sticky notes placed in separate locked envelopes forces every reader to spend `18` seconds opening envelopes before reading a single sentence.

> **Math Intuition & Go Deeper:** Bitmask vectorization, log-linear metadata scaling, and `256 MB` coalescing targets connect directly to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Iceberg v2 vs. v3 and Formula #3 (CoW vs. MoR vs. `.puffin` DV)

| Capability | Iceberg v2 (GA) | Iceberg v3 (Preview) | Lakehouse Impact |
| :--- | :--- | :--- | :--- |
| **Row-Level Delete Encoding** | Parquet/Avro positional & equality delete files | **`.puffin` binary deletion vectors** (64-bit Roaring bitmaps, max 1 active DV per data file per snapshot) | Order-of-magnitude smaller delete metadata; fast single-pass scan bitmasking |
| **Semi-Structured Data** | `STRING` JSON or rigid `STRUCT` | Native binary **`VARIANT`** (shredded JSON) | Schema-flexible telemetry & event payloads without full JSON string parsing |
| **Geospatial Types** | WKT / WKB strings or binary | Native **`geometry`** and **`geography`** types | Interoperable spatial predicates & bounding-box pruning |
| **Schema & Tracking** | Column IDs, hidden partitioning, partition evolution | Adds **default column values**, **row lineage**, and nanosecond timestamps | Safer zero-rewrite schema additions and incremental CDC change tracking |

### Formula #3: Iceberg Compaction & Read-Overhead Cost Model

`lakehouse_lab.medallion_model.iceberg_compaction_cost()` models compaction compute cost across `cow`, `mor`, and `v3_dv` given table size $G$ (GB), updated row fraction $u \in [0, 1]$, average data file size $s_{\text{mb}}$ (MB), and reference compaction rate $c_{\text{gb}}$ (`USD 0.0015/GB` in `lakehouse_lab/pricing.json`):

$$C_{\text{compact}} = (G_{\text{rewrite}} + G_{\text{del}}) \cdot c_{\text{gb}} \cdot \min\left(4.0, \ 1 + 0.1 \cdot \max\left(0, \ \frac{256}{s_{\text{mb}}} - 1\right)\right)$$

```python
import numpy as np

# Formula #3: 1,000 GB table, 5% scattered row updates, 256 MB target files (illustrative rate)
G, u, rate = 1000.0, 0.05, 0.0015
modes = [
    ("cow",   G * min(1.0, u * (256.0 / 64.0)), 0.0,          1.0),
    ("mor",   G * u,                            G * u * 0.15, 1.0 + u * 0.65),
    ("v3_dv", G * u,                            G * u * 0.015, 1.0 + u * 0.15),
]
for m, rw, dl, ro in modes:
    print(f"{m:6s} | rewrite={rw:5.1f} GB | del={dl:4.2f} GB | usd={((rw+dl)*rate):.4f} | read_overhead={ro:.4f}x")
```

## Automatic Table Management (`table-options`) and Security Rules (`table-rules`)

### Declarative `table-options` (Preview)

Generate validated property payloads via `lakehouse_lab.catalog_ops.build_table_options_payload()`:

| Property Key | Recommended Value | Behavior & Operational Limit |
| :--- | :--- | :--- |
| `gcp.biglake.bigquery-dml.enabled` | `"true"` | Enables BigQuery `INSERT`, `UPDATE`, `DELETE`, `MERGE`, and DDL on open-engine Iceberg tables (default enabled on BigQuery-created tables) |
| `gcp.biglake.table-management.enabled` | `"true"` | Automatically enables `bigquery-dml`; runs background **snapshot expiration/GC** and **coalesce compaction** (logged in `INFORMATION_SCHEMA.JOBS`) |
| `history.expire.max-snapshot-age-ms` | `"432000000"` (`5` days) | Default `5` days; recommended max `7` days for bounded storage overhead |
| `history.expire.min-snapshots-to-keep` | `"1"` | Retains at least the latest snapshot during expiration |
| `write.parquet.compression-codec` | `"zstd"` | Only **`zstd`** (default) and **`snappy`** are supported by automated table management |
| `write.target-file-size-bytes` | `"268435456"` (`256 MB`) | Coalesce triggers when avg file size falls below `50%` (`128 MB`), forcibly checked every `24` hours if eligible |

> [!WARNING]
> **Three Operational Gotchas in Automatic Table Management:**
> 1. **WAP Branch & Tag GC Pause:** Snapshot expiration is **completely skipped** while any Apache Iceberg branch or tag exists on the table. Drop temporary WAP audit branches immediately after publishing!
> 2. **Orphan Files Are Not Auto-Cleaned:** Aborted Spark/Dataflow tasks leave unreferenced Parquet files in Cloud Storage; pair Storage Insights (Lesson `01.2`) with scheduled grace-window cleanup.
> 3. **Sort Order Not Guaranteed:** Coalesce compaction merges tiny files without guaranteeing preservation of z-ordering or linear sort layouts—run explicit Spark sorted rewrites on clustering-sensitive Gold tables.

### Strict Nested `table-rules` Containment

On the Iceberg REST catalog endpoint, every table location **must** nest strictly beneath its parent namespace directory (`gs://{namespace_path}/.../{table_name}`), and Lakehouse automatically appends a **random string suffix** (`/{random_suffix}`) to the final table location to prevent collision attacks and harden multi-tenant isolation. Registering pre-existing Iceberg tables in single- or multi-bucket catalogs requires `biglake.tables.register` (`roles/biglake.admin`).

> [!NOTE]
> Treat custom `write.data.path` table properties cautiously and confirm runtime acceptance empirically in your target Lakehouse environment before relying on them in production; strict `table-rules` containment blocks any URI that escapes `gs://{namespace_path}/`.

## Read-Only `US` Borderless Lakehouse Public Datasets & Client Configuration

Google Cloud hosts zero-setup, read-only public Iceberg warehouses in the **`US`** multi-region via `https://biglake.googleapis.com/iceberg/v1/restcatalog`:

| Public Warehouse URI | Location | Representative Namespaces & Tables |
| :--- | :---: | :--- |
| `gs://lakehouse-public-data` | `US` (read-only) | `22` namespaces including `tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, and `geo_us_boundaries` |
| `gs://biglake-public-nyc-taxi-iceberg` | `US` (read-only) | `public_data.nyc_taxicab` and `public_data.nyc_taxicab_2021` |

Every client request carries `header.x-goog-user-project: <your-project-id>` (billing metadata/catalog usage to your project) and `header.X-Iceberg-Access-Delegation: vended-credentials`. Watch the **`rest.auth.type` client split** across Spark runtimes (modeled in `build_spark_iceberg_catalog_config()`):

- **`spark-sql` CLI (Iceberg `1.10+` shorthand):** `spark.sql.catalog.<cat>.rest.auth.type = google`
- **`DataprocSparkSession` (Managed Service for Apache Spark):** `spark.sql.catalog.<cat>.rest.auth.type = org.apache.iceberg.gcp.auth.GoogleAuthManager`

Verify client library compatibility against the Iceberg `1.9` versus `1.10` Lakehouse setup guides (linked below), and remember to manage Iceberg REST tables cleanly with `gcloud biglake iceberg tables {create|describe|list|update|delete}` or standard BigQuery/Spark SQL (`CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`).

## Break-It #2: Small-File Planning Storm, WAP GC Pause, and Namespace Escape

```mermaid
flowchart LR
    SF["64-100 Tiny Uncompacted<br/>Parquet Files (Live Demo)<br/>+ 100k Analytical Curve"] -->|"High Per-File Open &<br/>Manifest Parse Latency"| CMP["Coalesce Compaction<br/>(256 MB ZSTD Target)"]
    CMP --> FAST["1 Compacted Parquet File<br/>Minimal Planning Overhead"]
    ESC["Malicious / Misconfigured Path<br/>gs://bucket/ns/../escape"] -->|"validate_table_rule_path()"| BLK["Blocked Fail-Closed<br/>(ValueError before REST call)"]
```

1. **Part 2A — Live `64`–`100` Small Files vs. Compacted File + `100k` Analytical Curve:** `demo.py` and `demo.ipynb` generate `64` (configurable up to `256`) real synthetic micro-batch Parquet files inside a temporary directory (zero repo leftovers), coalesce them into `1` ZSTD Parquet file using PyArrow, measure actual local `pyarrow.dataset` metadata discovery and scan timing, and compare against `lakehouse_lab.medallion_model.small_file_planning_curve()` across `1` to `100,000` files (`~15 ms` at `1` file vs. `> 18,000 ms` metadata planning overhead at `100,000` files).
2. **Part 2B — WAP Branch/Tag Auto-GC Skip:** Creating a long-lived `audit_2026_q2` branch or `ml_release_v1` tag silently pauses automatic snapshot GC under `gcp.biglake.table-management.enabled = "true"`. Monitor retained snapshot counts and expire finished audit branches promptly.
3. **Part 2C — Namespace-Escape Path Rejection:** Passing `gs://other-bucket/medallion/orders` or `gs://my-project-id-lakehouse-ws/medallion/../escape` into `validate_table_rule_path()` fails closed locally (demonstrated inside a `tags=["raises-exception"]` cell in [`demo.ipynb`](./demo.ipynb)).

## Delta Lake 4.0 UniForm and BigLake Object Tables

- **Delta Lake 4.0 UniForm:** Enabling `delta.universalFormat.enabledFormats = 'iceberg'` via `ALTER TABLE` lets Delta Lake write Iceberg metadata alongside `_delta_log/` **without copying or rewriting Parquet files**. On managed Delta UniForm v3 tables, readers gain Iceberg v3 deletion vectors, `VARIANT`, and row lineage. In [`demo.ipynb`](./demo.ipynb), we write and inspect a local Delta table using pure-Python `deltalake` (`delta-rs`) with zero JVM!
- **BigLake Object Tables:** Expose read-only metadata (`uri`, `generation`, `content_type`, `size`, `md5_hash`, `updated`) over unstructured PDFs, images, audio, and video in Cloud Storage via a BigQuery Cloud Resource Connection—bringing unstructured AI corpora under unified row/column IAM and Knowledge Catalog governance.

## Hands-On Artifacts and Verification Commands

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook: Formula #3 CoW/MoR/v3-DV comparison, `table-options` & `table-rules` (**Break-It #2C** `tags=["raises-exception"]`), `US` public datasets & `rest.auth.type` split, **Break-It #2A** live `64` tiny Parquet vs. `1` ZSTD file benchmark + `100k` log-log curve, and JVM-free `deltalake` inspection |
| [`demo.py`](./demo.py) | CLI running Formula #3, live temporary `64`-file vs. compacted PyArrow dataset timing, `100k` curve summary, `table-rules` validation, and optional live `US` public REST `/v1/config` probe |
| [`demo.sql`](./demo.sql) | Pure `us-central1` DDL/SQL covering Iceberg table creation, `ALTER TABLE` schema evolution & `table-options`, Delta Lake external read table, and BigLake Object Table metadata query |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Implement `evaluate_iceberg_table_health()` auditing `table-options`, `table-rules`, WAP branches, and small-file ratios; write an Iceberg `ALTER TABLE` + Object Table audit query |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Complete verified reference implementations |

```bash
uv run python demo.py --print-plan
uv run python solution.py --print-plan
uv run python exercise.py  # Raises NotImplementedError until implemented
uv run python demo.py --sql-dry-run
```

## Official Documentation References

- [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Configure Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [Table Management and Security Rules](https://docs.cloud.google.com/lakehouse/docs/table-rules)
- [Use Iceberg v3 Binary Deletion Vectors](https://docs.cloud.google.com/lakehouse/docs/use-iceberg-v3-binary-deletion-vectors)
- [Set Up the Lakehouse Iceberg REST Catalog](https://docs.cloud.google.com/lakehouse/docs/set-up-lakehouse-iceberg-rest-catalog)
- [Configure Lakehouse Catalog for Iceberg 1.9](https://docs.cloud.google.com/lakehouse/docs/configure-lakehouse-catalog-iceberg-1-9)
- [Configure Lakehouse Catalog for Iceberg 1.10](https://docs.cloud.google.com/lakehouse/docs/configure-lakehouse-catalog-iceberg-1-10)
- [Create a Lakehouse Table](https://docs.cloud.google.com/lakehouse/docs/create-table)
- [Get Table Details](https://docs.cloud.google.com/lakehouse/docs/get-table-details)
- [List Tables](https://docs.cloud.google.com/lakehouse/docs/list-tables)
- [Alter a Lakehouse Table](https://docs.cloud.google.com/lakehouse/docs/alter-table)
- [Update Tables](https://docs.cloud.google.com/lakehouse/docs/update-tables)
- [Delete a Lakehouse Table](https://docs.cloud.google.com/lakehouse/docs/delete-table)
- [Manage Lakehouse Tables](https://docs.cloud.google.com/lakehouse/docs/manage-tables)
- [Apache Iceberg Puffin Specification](https://iceberg.apache.org/puffin-spec)
- [Delta Lake UniForm Documentation](https://docs.delta.io/delta-uniform)
- [Delta Lake Change Data Feed](https://docs.delta.io/delta-change-data-feed)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
