# 03.3 — Dissecting Real-World Bundles & BigQuery Sharding

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) · **Module Hub:** [Module 03 — Validation, Scanning & Reference Bundles](../README.md) · **Lecture:** [Lecture 03](../../lectures/03_validation_scanning_and_reference_bundles.md)

Raw warehouse schemas (`CREATE TABLE` DDL or `INFORMATION_SCHEMA.COLUMNS`) never capture the subtle operational traps that break analytical AI agents: multi-table COGS joins, daily sharded event families, Satoshi unit conversions, historical duplicate transaction hashes, frozen archive cutoffs, and ingested tag delimiter changes. OKF v0.3 encodes those hard-won domain invariants directly alongside the schema in plain Markdown.

This lesson dissects four canonical reference bundles mirrored as static synthetic snapshots under `data/bundles/` — **`acme_retail`**, **`ga4`**, **`crypto_bitcoin`**, and **`stackoverflow`** — implements BigQuery date-shard collapsing with `_SHARD_SUFFIX_RE`, and pairs each bundle with a guarded GoogleSQL query in [`demo.sql`](./demo.sql).

## 🧠 Intuition First

Consider what happens when an AI agent reads only raw column names without OKF context:

1. **Acme Retail (`acme_retail`):** Seeing `orders.net_revenue` and `products.cost`, an agent joins only `order_lines` and `products` and silently skips three operational cost tables (`fulfillment_costs`, `shipping_costs`, `payment_fees`), inflating gross margin by 10 to 15 percentage points.
2. **Google Analytics 4 (`ga4`):** Without shard collapsing, 92 daily tables (`events_20201101` through `events_20210131`) flood the bundle with near-identical files. Worse, querying `events_*` without `WHERE _TABLE_SUFFIX BETWEEN ...` scans every historical shard, and joining `UNNEST(event_params)` / `CROSS JOIN T.event_params` without `COUNT(DISTINCT user_pseudo_id)` multiplies row counts.
3. **Bitcoin (`crypto_bitcoin`):** Output `value` is stored in integer **Satoshis** (`1 BTC = 100,000,000 Satoshis`). Omitting `/ 100000000.0` overstates monetary volume by `10^8`. Moreover, two historical coinbase pairs predating **`BIP-0030`** reuse identical `transaction_hash` values across different blocks, so exact joins need `(block_number, transaction_hash)`.
4. **Stack Overflow (`stackoverflow`):** The public BigQuery dataset is a **static archive frozen around `2022-11-25`**, and `posts_questions.tags` stores **pipe-separated** strings (`python|sql|bigquery`) rather than the raw Stack Exchange XML angle-bracket format (`<python><sql>`). Writing `tags LIKE '%<python>%'` silently returns zero rows.

Collapsing $S$ daily shards into a single wildcard concept compresses bundle size by an exact factor of $S$:

$$\text{Shard Compression Ratio} = \frac{S_{\text{raw}}}{1} = S_{\text{raw}}$$

```python
import re

# Upstream BigQuerySource sharding pattern (`src/reference_agent/sources/bigquery.py`)
_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")
m = _SHARD_SUFFIX_RE.match("events_20210131")
# prefix="events_", suffix="20210131" -> collapsed concept file `tables/events_.md`
```

One `tables/events_.md` concept replaces 92 redundant files and teaches every downstream agent to prune `_TABLE_SUFFIX` before paying for BigQuery scan bytes.

## Four-Bundle Domain Trap Architecture

```mermaid
flowchart TB
    SRC["Raw BigQuery DDL (Insufficient for Safe SQL)"] --> SHARD["BigQuerySource _SHARD_SUFFIX_RE Collapser"]
    SHARD --> B1["acme_retail: 4-Component COGS (1 Inner JOIN + 3 LEFT JOINs)"]
    SHARD --> B2["ga4: tables/events_.md (_TABLE_SUFFIX + CROSS JOIN T.event_params)"]
    SHARD --> B3["crypto_bitcoin: outputs / 100000000.0 + BIP-0030 Composite Key"]
    SHARD --> B4["stackoverflow: 2022-11-25 Archive + SPLIT(tags, pipe) vs angle tags"]
    B1 --> SQL["Validated Parameterized GoogleSQL (demo.sql)"]
    B2 --> SQL
    B3 --> SQL
    B4 --> SQL
```

### Reference Bundle Dissection Matrix

| Bundle Snapshot | Path in Workshop | Core Warehouse Trap | Verified SQL Pattern in [`demo.sql`](./demo.sql) |
| :--- | :--- | :--- | :--- |
| **`acme_retail`** | `data/bundles/acme_retail_v03/` | 4-component COGS (`product_cost` inner `JOIN` + `fulfillment_cost`, `shipping_cost`, `payment_fee` `LEFT JOIN`s) | CTEs joining `orders`, `order_lines`, `products`, `fulfillment_costs`, `shipping_costs`, `payment_fees` |
| **`ga4`** | `data/bundles/snapshots/ga4/` | 92 daily date-sharded tables (`events_YYYYMMDD`) + repeated `ARRAY<STRUCT>` `event_params` | `FROM ...events_* AS T CROSS JOIN T.event_params AS ep WHERE T._TABLE_SUFFIX BETWEEN ...` |
| **`crypto_bitcoin`** | `data/bundles/snapshots/crypto_bitcoin/` | Integer Satoshi units (`1e8` per BTC) + `BIP-0030` duplicate coinbase `transaction_hash` across blocks `91722`/`91880` and `91812`/`91842` | `SUM(value) / 100000000.0` + composite `(block_number, transaction_hash)` |
| **`stackoverflow`** | `data/bundles/snapshots/stackoverflow/` | Static archive ending `2022-11-25` + pipe-separated `tags` (`\|`) instead of XML `<python><sql>` | `WHERE creation_date <= TIMESTAMP('2022-11-25 23:59:59+00') AND 'python' IN UNNEST(SPLIT(tags, '\|'))` |

> [!NOTE]
> **Billing Notice for Optional Live Public-Dataset Queries:** If you run the `ga4`, `crypto_bitcoin`, or `stackoverflow` statements in [`demo.sql`](./demo.sql) against live `bigquery-public-data.*` tables, BigQuery bills query scan bytes strictly to **your configured caller project** (capped by `maximum_bytes_billed`). Default `--dry-run` execution runs 100% offline with zero network traffic and zero BigQuery charges.

## Hands-On Walkthrough

Inspect [`demo.sql`](./demo.sql) and run [`demo.py`](./demo.py) in `--dry-run` mode to:

1. Validate all four local bundles (`acme_retail_v03`, `snapshots/ga4`, `snapshots/crypto_bitcoin`, `snapshots/stackoverflow`) with `okf_lab.validator.validate_bundle()`.
2. Collapse a realistic mixed table list (daily `events_20201101`..`events_20210131`, monthly `revenue_202601`..`revenue_202603`, and non-sharded `orders`) using `_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")`.
3. Parse and canonicalize every GoogleSQL statement in [`demo.sql`](./demo.sql) using `okf_lab.attestation.canonicalize_googlesql()`, verifying read-only `SELECT`/`WITH` entry tokens and zero forbidden keywords.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "03.3_dissecting_real_world_bundles_and_bigquery_sharding",
  "bundles_validated": {
    "acme_retail_v03": {"ok": true, "concepts": 9},
    "ga4": {"ok": true, "concepts": 3},
    "crypto_bitcoin": {"ok": true, "concepts": 2},
    "stackoverflow": {"ok": true, "concepts": 2}
  },
  "sharding_collapse": {
    "raw_table_count": 9,
    "collapsed_family_count": 3,
    "families": {"events_": 5, "revenue_": 3, "orders": 1}
  },
  "demo_sql_statements_canonicalized": 4
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run the Lesson 03.3 offline inspection and sharding walkthrough
uv run python 03_validation_scanning_and_reference_bundles/03.3_dissecting_real_world_bundles_and_bigquery_sharding/demo.py --dry-run

# 2. Validate demo.sql syntax offline via the repository BigQuery dry-run validator
cd ../.. && tools/.venv/bin/python tools/bq_dry_run.py --workshop open-knowledge-format

# 3. Run the reference solution
cd workshops/open-knowledge-format
uv run python 03_validation_scanning_and_reference_bundles/03.3_dissecting_real_world_bundles_and_bigquery_sharding/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `collapse_sharded_tables(table_names)` — group date-sharded tables matching `^(?P<prefix>.+?)(?P<suffix>\d{6,8})$` under their `prefix` wildcard key while preserving non-sharded tables verbatim.
2. `audit_snapshot_bundle_invariants(bundles_root)` — scan `acme_retail_v03`, `ga4`, `crypto_bitcoin`, and `stackoverflow` snapshots and verify each bundle passes `validate_bundle(..., strict=False)` and contains its expected domain invariant markers (`LEFT JOIN`, `_TABLE_SUFFIX`, `100000000.0`, `2022-11-25`).
3. `verify_demo_sql_statements(sql_path)` — split [`demo.sql`](./demo.sql) into individual statements and verify every statement passes `canonicalize_googlesql()` as read-only GoogleSQL.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Warehouse Quirk Traps

| Domain Quirk | Broken Agent Query | Silent Failure Mode | OKF Concept Prevention |
| :--- | :--- | :--- | :--- |
| **Acme Retail COGS** | Joins `orders` + `order_lines` + `products` only | Inflates gross margin by omitting fulfillment, shipping, and payment fees | `acme_retail_v03/metrics/gross-margin.md` + `computations/gross-margin-period.md` |
| **GA4 Shards & `event_params`** | `SELECT COUNT(*) FROM ...events_* CROSS JOIN event_params` | Unpruned full-history scan + parameter row explosion | `snapshots/ga4/tables/events_.md` + `references/metrics/n_day_active_users.md` |
| **Bitcoin Satoshi & `BIP-0030`** | `SUM(value)` joined only on `transaction_hash` | `10^8` overstatement + duplicate rows on blocks `91722`/`91880` and `91812`/`91842` | `snapshots/crypto_bitcoin/tables/outputs.md` + `duplicate_transactions.md` |
| **Stack Overflow Archive & Tags** | `WHERE creation_date >= '2025-01-01'` or `tags LIKE '%<python>%'` | Returns zero rows silently (archive frozen `2022-11-25`, tags use `\|`) | `snapshots/stackoverflow/datasets/stackoverflow.md` + `tables/posts_questions.md` |

## Key Takeaways

- Schema DDL alone cannot protect AI agents from unit mismatches (`1e8` Satoshis), composite-key edge cases (`BIP-0030`), archive freeze dates (`2022-11-25`), or delimiter transforms (`|` vs. `<python><sql>`).
- Collapsing `YYYYMM` / `YYYYMMDD` BigQuery shards via `_SHARD_SUFFIX_RE` prevents concept proliferation and puts `_TABLE_SUFFIX` pruning rules front and center.
- Validate every bundle-derived SQL query through `canonicalize_googlesql()` and `tools/bq_dry_run.py` before running against BigQuery.

## Authoring Checklist for Real-World Warehouse Bundles

1. **Collapse Date-Sharded Tables Early:** Detect `YYYYMM` (`6`-digit) and `YYYYMMDD` (`8`-digit) suffixes with `_SHARD_SUFFIX_RE` and emit a single wildcard concept (`tables/events_.md`) documenting exact `_TABLE_SUFFIX` bounds.
2. **Document Units & Scaling Divisors Explicitly:** Never assume column names like `value` or `amount` imply whole currency or whole coin units; state exact divisors (`/ 100000000.0` for Satoshis, `/ 10000.0` for basis points) right under the schema table.
3. **Record Composite Keys & Historical Anomalies:** Call out consensus or ingestion anomalies (`BIP-0030` duplicate coinbase hashes, multi-row fanout under `CROSS JOIN T.event_params`) alongside the exact safe aggregation (`COUNT(DISTINCT ...)`).
4. **Pin Static Archive Boundaries:** When documenting historical or frozen datasets (`2022-11-25` on Stack Overflow), state the exact cutoff in both `description` and body prose so agents never report zero rows as "no recent activity."
5. **Pair Prose Quirks with Executable Reference SQL:** Keep a verified GoogleSQL example (as in [`demo.sql`](./demo.sql)) checked in CI so delimiter assumptions (`SPLIT(tags, '|')` vs. `<python><sql>`) stay testable.

## Self-Check Review Questions

1. **Why does `_SHARD_SUFFIX_RE` match `\d{6,8}` rather than `\d+`?**
   <details><summary>Answer</summary>Matching 6 to 8 trailing digits specifically targets `YYYYMM` monthly shards and `YYYYMMDD` daily shards while avoiding false collapses on versioned tables such as `orders_v2` or `events_2026`.</details>
2. **Why does querying `stackoverflow.posts_questions` with `tags LIKE '%<python>%'` fail silently?**
   <details><summary>Answer</summary>BigQuery's ingested `posts_questions.tags` column converts XML angle-bracket tags (`<python><sql>`) into pipe-delimited strings (`python|sql`). Use `'python' IN UNNEST(SPLIT(tags, '|'))` instead.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF Examples & Reference Bundles | [OKF Examples (`okf.md/examples`)](https://okf.md/examples) |
| BigQuery Sharding Walker | [`src/reference_agent/sources/bigquery.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/bigquery.py) |
| GA4 Reference Bundle (`events_.md`) | [`bundles/ga4/tables/events_.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/tables/events_.md) |
| Crypto Bitcoin Bundle (`outputs.md`) | [`bundles/crypto_bitcoin/tables/outputs.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/outputs.md) |
| Stack Overflow Bundle (`posts_questions.md`) | [`bundles/stackoverflow/tables/posts_questions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_questions.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
