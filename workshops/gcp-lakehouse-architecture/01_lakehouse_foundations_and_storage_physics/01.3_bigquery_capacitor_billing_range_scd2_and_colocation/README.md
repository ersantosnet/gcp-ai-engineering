# Lesson 01.3: BigQuery Capacitor, Storage Billing, `RANGE` SCD2, and Co-Location (Break-It #1)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Break-It Lab:** `#1` (Cross-Location Join Crash & High-Churn `PHYSICAL` Billing Spike)
**Module:** [Module 01 — Lakehouse Foundations and Storage Physics](../README.md) | **Lecture:** [Lecture 01](../../lectures/01_lakehouse_foundations_and_storage_physics.md) | **ADR:** [ADR 01](../../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | **Notebook:** [`demo.ipynb`](./demo.ipynb)

Understanding BigQuery's internal **Capacitor** columnar engine on **Colossus** prevents two of the costliest surprises in enterprise Google Cloud lakehouses: switching a high-churn staging dataset to `PHYSICAL` storage billing only to watch Time Travel and Fail-Safe bytes inflate the monthly invoice, and mixing `US` multi-region public tables with `us-central1` writable datasets in one SQL job. In this lesson you derive the `LOGICAL` versus `PHYSICAL` break-even rule (**Formula #1**), model the `10 MiB` per-referenced-table minimum query charge (**Formula #5**), write leak-free Slowly Changing Dimension Type 2 (SCD2) queries with GoogleSQL `RANGE<DATE>` (`RANGE_INTERSECT`, `RANGE_SESSIONIZE`, `GAP_FILL`), execute Lakehouse namespace and DML lifecycle operations, and reproduce then remediate **Break-It #1**.

## 🧠 Intuition First

Think of BigQuery's two storage billing models as two ways to rent a self-storage unit:

- **`LOGICAL` billing** charges a lower rate per cubic foot based on the **unpacked volume** of your furniture—and throws in a free 7-day "undo" room (**Time Travel**) plus a free 7-day disaster-recovery vault (**Fail-Safe**) at no extra charge.
- **`PHYSICAL` billing** charges roughly **twice the rate** per cubic foot, measured **after vacuum-sealing** every item into tight Capacitor blocks—**but you also pay for every vacuum-sealed box sitting inside Time Travel and Fail-Safe!**

If you pack winter coats once and rarely touch them (low-churn Silver/Gold tables compressing `5x`–`10x`), vacuum-sealing cuts your bill dramatically. If you throw out and repack the entire apartment twice a day (high-churn Bronze staging tables running full overwrites or large `MERGE` jobs), the 7-day undo room and mandatory 7-day disaster vault hold several copies of the apartment at double the per-GiB rate, blowing past `LOGICAL` billing!

> **Math Intuition & Go Deeper:** Columnar bit-packing, numeric byte widths, and amortized query minimums connect to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb).

## Capacitor on Colossus: Why Compression Ratios Vary

BigQuery stores native tables as immutable columnar blocks replicated across **Colossus** (Google's distributed filesystem) using the **Capacitor** encoding engine:

1. **Dictionary Encoding & Bit-Packing:** Low-cardinality strings (`region`, `status`, `channel`) map to compact integer IDs packed to the minimum bit width needed per block.
2. **Run-Length Encoding (RLE) & Adaptive Reordering:** Capacitor analyzes real query predicates and permutes row order inside blocks to maximize contiguous runs, drastically shrinking repetitive timestamps, currencies, and clustered keys.
3. **Zero-Slot Background Re-Clustering:** Unlike static Parquet files that require explicit compaction jobs to restore clustering after streaming inserts, BigQuery continuously re-clusters native tables in the background without charging query slots.
4. **High-Entropy Exceptions:** Random UUID strings, encrypted blobs, dense float embeddings, and pre-compressed base64 payloads resist dictionary and RLE encoding—often staying near `1.0x`–`1.8x` compression, where `PHYSICAL` billing **always** loses to `LOGICAL`.

## Operational Formulas: Storage Break-Even and Query Floor

### Formula #1: `PHYSICAL` vs. `LOGICAL` Active Storage Billing Break-Even

Given active logical bytes $L$ (TiB), Capacitor compression ratio $r > 0$, Time Travel ratio $\tau_{\text{tt}}$ (compressed Time Travel bytes divided by active physical bytes), and mandatory 7-day Fail-Safe ratio $\tau_{\text{fs}}$:

$$C_{\text{phys}} = \frac{L}{r} \cdot (1 + \tau_{\text{tt}} + \tau_{\text{fs}}) \cdot p_{\text{phys}}, \qquad r_{\text{be}} = \frac{p_{\text{phys}}}{p_{\text{log}}} \cdot (1 + \tau_{\text{tt}} + \tau_{\text{fs}})$$

Using illustrative `us-central1` public reference rates in `lakehouse_lab/pricing.json` (`p_log = USD 0.02/GiB-mo`, `p_phys = USD 0.04/GiB-mo`, ratio `2.0x`), switch a dataset to `PHYSICAL` only when measured compression $r > r_{\text{be}}$:

```python
import numpy as np

# Formula #1: Illustrative us-central1 rates (p_phys=0.04, p_log=0.02 USD/GiB-mo)
r_actual = 4.0
for label, tt, fs in [("Curated Gold", 0.05, 0.05), ("Daily MERGE Silver", 0.40, 0.40), ("Hourly Overwrite Bronze", 1.50, 1.50)]:
    r_be = (0.04 / 0.02) * (1.0 + tt + fs)
    winner = "PHYSICAL" if r_actual > r_be else "LOGICAL"
    print(f"{label:24s} | r_be={r_be:4.2f}x | actual={r_actual:.1f}x -> {winner}")
```

| Dataset Profile | Active Logical | Compression $r$ | Time Travel + Fail-Safe ($\tau_{\text{tt}} + \tau_{\text{fs}}$) | Break-Even $r_{\text{be}}$ | Recommended Model |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Curated Gold Mart** | `100 TiB` | `8.0x` | `0.10` (`5% + 5%`) | `2.20x` | **`PHYSICAL`** |
| **Daily Incremental Silver** | `100 TiB` | `5.0x` | `0.80` (`40% + 40%`) | `3.60x` | **`PHYSICAL`** |
| **High-Churn Bronze Staging** | `100 TiB` | `4.0x` | `3.00` (`150% + 150%`) | `8.00x` | **`LOGICAL`** |
| **UUID / Encrypted Payload Table** | `100 TiB` | `1.3x` | `0.10` (`5% + 5%`) | `2.20x` | **`LOGICAL`** |

> [!IMPORTANT]
> Changing a dataset's `storage_billing_model` takes `24` hours to propagate and imposes a `14`-day cooldown between switches. Always query `region-us-central1.INFORMATION_SCHEMA.TABLE_STORAGE` across at least 14 days of steady-state churn before switching production datasets, and note that Time Travel can be shortened from `7` days down to `2` days (`max_time_travel_hours = 48`), whereas `7`-day Fail-Safe is fixed and non-configurable.

### Formula #5: BigQuery `10 MiB` Per-Referenced-Table Join Billing Floor

On-demand BigQuery queries bill a minimum of **`10 MiB` (`10,485,760` bytes)** for **each referenced table**, even when only a few kilobytes of columns are read:

$$B_{\text{billed}} = \sum_{i=1}^{k} \max(b_i, \ 10{,}485{,}760)$$

```python
import numpy as np

# Formula #5: Joining five small 8 KiB dimension tables still bills 50 MiB
table_bytes = np.array([8_192, 8_192, 8_192, 8_192, 8_192])
billed = int(np.maximum(table_bytes, 10_485_760).sum())
print(f"Actual={int(table_bytes.sum()):,} B | Billed={billed:,} B ({billed / 1024**2:.0f} MiB)")
```

Because a 5-table small star-schema join hits `50 MiB` immediately, `lakehouse_lab.config.MIN_BYTES_BILLED` enforces a **`52,428,800`-byte (`50 MiB`) floor** (and `104,857,600`-byte / `100 MiB` default cap) across every lesson and Studio query.

## Temporal SCD Type 2 with GoogleSQL `RANGE<DATE>`

Replacing paired `(valid_from, valid_to)` columns with a single half-open `RANGE<DATE>` column (`[lower, upper)`) eliminates overlapping-interval joins and `9999-12-31` sentinel hacks:

- **`RANGE_INTERSECT(r1, r2)`:** Computes the exact overlapping sub-interval between two ranges (for example, joining `customer_tier_scd2.valid_period` with a regional pricing contract range; use `RANGE_OVERLAPS(r1, r2)` in the `ON` predicate so non-overlapping pairs never raise an error).
- **`RANGE_SESSIONIZE(TABLE t, 'valid_period', ['customer_id', 'tier'], 'MEETS')`:** Merges consecutive or overlapping slices sharing the same customer and tier into unified contiguous spans (`'MEETS'` coalesces `[2025-01-01, 2026-01-01)` and `[2026-01-01, 2026-12-31)`).
- **`GAP_FILL(TABLE t, 'event_ts', INTERVAL 1 HOUR, ...)`:** Normalizes irregular IoT or pricing time series onto a dense uniform grid using `'locf'` (last observation carried forward) or `'linear'` interpolation before downstream analytics or ML feature generation.

## Break-It #1: Dual-Location Join Crash and High-Churn `PHYSICAL` Spike

```mermaid
flowchart LR
    subgraph Broken["Break-It #1A: Cross-Location Join (FAILS)"]
        U1["US Public Dataset<br/>nyc_taxicab (US)"] -->|"Single SQL JOIN"| ERR["BigQuery Error:<br/>Dataset not found in location us-central1"]
        R1["Writable Gold Table<br/>gold_orders (us-central1)"] -->|"Single SQL JOIN"| ERR
    end

    subgraph Fixed["Remediation: Location-Isolated Execution"]
        U2["US Public Query<br/>job location = US"] --> STG["Optional Bounded Extract<br/>Staged into us-central1"]
        R2["Regional Query<br/>job location = us-central1"] --> OK["Co-Located Join<br/>Passes sql_guard & BigQuery"]
        STG --> OK
    end
```

### Failure 1A: Joining `US` Public Iceberg Against `us-central1` Writable Tables

1. **Trigger:** Submit a single query joining `my-project-id.lakehouse_catalog.medallion.gold_orders` (`us-central1`) with `biglake-public-nyc-taxi-iceberg.public_data.nyc_taxicab` (`US`).
2. **Root Cause:** BigQuery executes every query job inside a single regional or multi-region location; it cannot join tables across `US` and `us-central1` in one statement.
3. **Detection & Fix:** Run `lakehouse_lab.sql_guard.validate_sql_guardrails(sql, readonly=True, expected_location="us-central1")` before submitting (which invokes `detect_cross_location_join()`). Keep zero-setup public exploration inside `location="US"` jobs, and stage only compact, bounded extracts into `us-central1` when joining with writable regional data. In [`demo.ipynb`](./demo.ipynb), an intentionally failing cell tagged `raises-exception` proves this guard catches the invalid join before any cloud slot executes.

### Failure 1B: High-Churn `PHYSICAL` Storage Billing Spike

1. **Trigger:** Set `storage_billing_model = 'PHYSICAL'` on a high-churn `100 TiB` Bronze table experiencing `1.5x` Time Travel churn and `1.5x` Fail-Safe churn at `3.0x` compression.
2. **Root Cause:** Effective billed physical storage reaches $(100 / 3.0) \times (1 + 1.5 + 1.5) = 133.33\text{ TiB}$—billed at `2x` the per-GiB rate (`USD 5,461.33/mo` vs. `USD 2,048.00/mo` `LOGICAL`, a **2.67x** cost spike!).
3. **Fix:** Pin high-churn Bronze datasets to `LOGICAL` (as enforced in `data/seed_lakehouse_tables.sql`), reduce staging table churn with incremental append/partition swaps or `TEMP TABLE`s (which bypass long-term Fail-Safe bloat), and reserve `PHYSICAL` strictly for low-churn Silver and Gold schemas verified via `INFORMATION_SCHEMA.TABLE_STORAGE`.

## Lakehouse Namespace, Query, and DML Operations

When working with 4-part `Project.Catalog.Namespace.Table` (`P.C.N.T`) Iceberg REST tables inside BigQuery (`us-central1`), coordinate namespace lifecycle and DML using the standard Lakehouse workflow:

- Create and clean up namespaces via `gcloud biglake iceberg namespaces create/delete` or `CREATE SCHEMA` / `DROP SCHEMA` within your Iceberg REST catalog.
- Run `INSERT`, `UPDATE`, `DELETE`, and `MERGE` against open-engine Iceberg tables once `gcp.biglake.bigquery-dml.enabled = 'true'` is set (enabled by default for BigQuery-created Iceberg tables).
- Query 4-part `P.C.N.T` tables directly from BigQuery Studio Console, `bq query --location=us-central1`, or `lakehouse_lab.sql_runner.execute_query_guarded()`.

## Hands-On Artifacts and Verification Commands

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook: Formula #1 `LOGICAL` vs. `PHYSICAL` heat/line plot, Formula #5 `10 MiB`/table floor, `RANGE<DATE>` SCD2 live/dry-run queries, **Break-It #1A** (`tags=["raises-exception"]` cross-location join crash + fix), and **Break-It #1B** high-churn `PHYSICAL` spike |
| [`demo.py`](./demo.py) | CLI running Formula #1, Formula #5, and Break-It #1 diagnostics offline (`--print-plan`) and guarded `us-central1` `RANGE` SQL live |
| [`demo.sql`](./demo.sql) | Pure `us-central1` GoogleSQL demonstrating `LOGICAL` vs. `PHYSICAL` `TABLE_STORAGE` calculation, `RANGE_INTERSECT`, `RANGE_SESSIONIZE`, `GAP_FILL`, and 4-part Iceberg DML/query patterns |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Implement `audit_dataset_billing_and_sql()` classifying datasets + blocking cross-location joins; write a `RANGE_INTERSECT` point-in-time customer-tier overlap query |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Complete verified reference implementations |

```bash
uv run python demo.py --print-plan
uv run python solution.py --print-plan
uv run python exercise.py  # Raises NotImplementedError until implemented
uv run python demo.py --sql-dry-run
```

## Official Documentation References

- [Create a Lakehouse Namespace](https://docs.cloud.google.com/lakehouse/docs/create-namespace)
- [Delete a Lakehouse Namespace](https://docs.cloud.google.com/lakehouse/docs/delete-namespace)
- [Insert Data into Iceberg Tables](https://docs.cloud.google.com/lakehouse/docs/insert-data)
- [Modify Data Using DML](https://docs.cloud.google.com/lakehouse/docs/modify-data-dml)
- [Query a Lakehouse Table](https://docs.cloud.google.com/lakehouse/docs/query-table)
- [Query Iceberg Tables in the Google Cloud Console](https://docs.cloud.google.com/lakehouse/docs/query-iceberg-tables-console)
- [Query Iceberg Tables with Lakehouse](https://docs.cloud.google.com/lakehouse/docs/query-iceberg-tables-with-lakehouse)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)
- [Introduction to BigQuery Table Clones](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [Create BigQuery Table Snapshots](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
