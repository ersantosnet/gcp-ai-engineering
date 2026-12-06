# Lesson 08.1 — Migration Assessment, SQL Translator & Parity Validation

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Region:** `us-central1` · **Billing Floor:** `50 MiB` (`100 MiB` default)
**Navigation:** [Module 08 Index](../README.md) · [Interactive Notebook](./demo.ipynb) · [Lecture 08](../../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) · [ADR 08](../../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) · [Next: 08.2 ->](../08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/README.md)

Every dependable zero-downtime migration starts with quantitative workload discovery, deterministic SQL dialect translation, and single-pass cryptographic parity validation. This lesson builds a four-axis migration wave scorer, evaluates cross-dialect translation rules across **Databricks Spark SQL, Snowflake, Apache Hive, Amazon Redshift, and Teradata** (including **Batch & Interactive SQL Translator** workflows and **Migration MCP** awareness), and runs four-tier parity SQL (`INFORMATION_SCHEMA.COLUMNS`, row counts, fixed-scale UTC aggregates, and order-independent `FARM_FINGERPRINT` + `BIT_XOR` + `SUM` digests) engineered around BigQuery's `10 MiB` per-table billing floor.

## 🧠 Intuition First

Imagine moving a multi-branch accounting ledger from five regional filing systems into one headquarters vault. Counting folders tells you whether a box fell off the truck, not whether someone flipped a minus sign or dropped cents when converting currencies. If you sort every receipt alphabetically across both buildings just to compare them, you burn the entire weekend sorting instead of auditing.

An **order-independent row fingerprint** solves that problem the same way a bank proof-sheet works. Canonicalize each row into an unambiguous text string (UTC timestamps, fixed decimal scale, explicit `NULL` sentinel), hash each row to a 64-bit integer with `FARM_FINGERPRINT`, and combine hashes using `BIT_XOR`—which gives the exact same result regardless of the order distributed workers scan partitions. Because two identical duplicate rows cancel under pure XOR ($h \oplus h = 0$), pair `BIT_XOR` with `COUNT(*)` and `SUM(CAST(h AS BIGNUMERIC))` in the **exact same table scan** so you catch both silent byte corruption and accidental duplicate rows while paying BigQuery's `10 MiB` per-table minimum charge only once.

> **Math Intuition & Go Deeper:** Connect order-independent fingerprinting, decimal precision, and single-pass aggregation to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Hashing and Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Learning Objectives

By completing this lesson, you will be able to:

1. Score source workloads across data gravity, SQL/procedural complexity, consumer fan-out, and governance surface to assign low-risk migration waves (`Wave 1`–`Wave 3`).
2. Configure **BigQuery Migration Service** Batch and Interactive SQL Translators using metadata ZIPs and YAML object-mapping configs across five legacy SQL dialects, and explain where Migration MCP fits safely.
3. Catch silent cross-dialect semantic traps (`NUMBER(38, s)` -> `BIGNUMERIC`, Redshift `DATEDIFF` argument reversal, Spark `UNNEST` empty-array drops, Teradata integer division, Hive string coercion).
4. Write single-pass four-tier parity validation SQL combining schema comparison, `COUNT(*)`, fixed-scale aggregates, `BIT_XOR(FARM_FINGERPRINT(...))`, and `SUM(CAST(... AS BIGNUMERIC))`.
5. Quantify parity query cost overhead under BigQuery's `10 MiB` per-referenced-table billing floor using `lakehouse_lab.medallion_model.bigquery_join_billing_floor()`.

## Architecture & Workflow

```mermaid
flowchart LR
    Inv["Legacy Catalog & Query Logs<br/>(Databricks / Snowflake / Hive /<br/>Redshift / Teradata)"] --> Assess["Migration Assessment<br/>(4-Axis Wave Scoring)"]
    Assess --> Zip["Metadata ZIP +<br/>YAML Mapping Config"]
    Zip --> Batch["Batch SQL Translator<br/>(GCS Input -> GoogleSQL)"]
    Batch --> Inter["Interactive SQL Translator &<br/>MCP Dry-Run Feedback Loop"]
    Inter --> Guard["sql_guard + $0 BQ Dry-Run<br/>(max_bytes_billed >= 50 MiB)"]
    Guard --> Parity["Single-Pass 4-Tier Parity SQL<br/>(Schema · Count · Aggregates ·<br/>BIT_XOR + SUM Fingerprint)"]
    Parity --> Gate{"Zero Diff?"}
    Gate -- "Yes" --> Approve["Approve Wave Promotion"]
    Gate -- "No" --> Diff["Extract Mismatched PKs<br/>& Dialect Root Cause"]
```

## Four-Axis Migration Assessment & Wave Assignment

Never schedule migration waves alphabetically or by loudest stakeholder. Score each workload from `0` to `100` using four weighted operational signals:

| Axis | Weight | Measurable Inputs | High-Risk Trigger |
| :--- | :---: | :--- | :--- |
| **Data Gravity & Churn** | `25%` | Table size (TiB), daily mutation %, monthly scan TiB, small-file ratio | `> 50 TiB` or `> 10%` daily updates/deletes |
| **Dialect & Procedural Complexity** | `30%` | ANSI SQL % vs. stored procedures (`BTEQ`, `PL/SQL`, Snowpark, Python UDFs, Hive `SerDe`s, `dbutils`) | Custom JVM/Python UDFs or dynamic SQL generation |
| **Consumer Fan-Out & SLA** | `25%` | Downstream dashboards, external shares, ML feature stores, recovery window | Financial close SLA or `> 20` active consumer teams |
| **Governance & Security Surface** | `20%` | RLS predicates, column masking, Ranger policies, CMEK/EKM, VPC-SC egress rules | Cross-region regulated PII or custom encryption keys |

A compact scoring function maps composite risk directly into execution waves:

```python
score = 0.25 * gravity + 0.30 * dialect + 0.25 * fanout + 0.20 * governance
wave = "Wave 1 (Fast Pilot)" if score < 35 else ("Wave 2 (Core CDC)" if score < 70 else "Wave 3 (Critical)")
```

## Batch vs. Interactive SQL Translator & Migration MCP Awareness

BigQuery Migration Service exposes two modes of its automated SQL translator alongside agentic MCP tooling:

| Capability | Batch SQL Translator | Interactive SQL Translator | Migration MCP + Dry-Run Loop |
| :--- | :--- | :--- | :--- |
| **Best Use Case** | Translating hundreds or thousands of `.sql` / `.hql` / `.bteq` scripts in parallel from GCS | Ad-hoc analyst queries, debugging one query, tuning YAML object-mapping rules | Assisted iterative repair of stubborn dialect constructs with instant `\$0` dry-run checks |
| **Inputs** | GCS input prefix + **metadata ZIP** (DDL schema catalog) + **YAML config** (name mapping, defaults, UDF overrides) | Single SQL snippet + source dialect selector + optional session mapping JSON | Schema context (Knowledge Catalog / `INFORMATION_SCHEMA`), SQL snippet, dry-run diagnostics |
| **Output Artifacts** | Translated GoogleSQL files in GCS + translation summary CSV + line-level warning report | Side-by-side GoogleSQL + inline translation messages in BigQuery Studio | Proposed SQL patch verified by `validate_sql_guardrails` and BigQuery dry-run |
| **Hard Rule** | Always attach the metadata ZIP so decimal scales, `DATE`/`TIMESTAMP`, and `STRUCT` fields resolve accurately | Export proven mapping edits back into version-controlled Batch YAML config | **Never** treat LLM or translator compilation as parity proof—always pass Tier 1–4 SQL checks |

### High-Impact Cross-Dialect Semantic Traps

Even when translated SQL passes BigQuery dry-run with zero syntax errors, these five constructs silently diverge if left unreviewed:

| Source Dialect | Legacy Expression | Safe GoogleSQL Translation | Why Naive Translation Breaks |
| :--- | :--- | :--- | :--- |
| **Databricks Spark SQL** | `SELECT id, x FROM t LATERAL VIEW explode(arr) e AS x` | `SELECT id, x FROM t, UNNEST(arr) AS x` (or `LEFT JOIN UNNEST(arr) AS x` for `explode_outer`) | Inner `UNNEST` silently drops rows with `NULL` or empty arrays (`[]`) |
| **Snowflake** | `CAST(amt AS NUMBER(38, 10))` | `CAST(amt AS BIGNUMERIC)` | `NUMERIC` has fixed scale `9`; `FLOAT64` introduces IEEE-754 rounding drift |
| **Apache Hive** | `NVL(CAST(raw_code AS INT), -1)` | `COALESCE(SAFE_CAST(raw_code AS INT64), -1)` | Hive `CAST('abc' AS INT)` returns `NULL`, whereas GoogleSQL `CAST` raises an error |
| **Amazon Redshift** | `DATEDIFF(day, start_dt, end_dt)` | `DATE_DIFF(end_dt, start_dt, DAY)` | Redshift flips `start` and `end` order, inverting the sign of every interval |
| **Teradata** | `total_units / box_size` (both `INTEGER`) | `DIV(total_units, box_size)` | Teradata truncates integer division; GoogleSQL `/` promotes to `FLOAT64` |

### Sample Batch SQL Translator YAML Mapping

```yaml
type: object_name_mapping
name_map:
  - source:
      type: RELATION
      database: LEGACY_EDW
      schema: CORE_SALES
      relation: FACT_ORDERS
    target:
      database: "${PROJECT_ID}"
      schema: "lakehouse_bronze"
      relation: "orders_raw"
```

## Four-Tier Single-Pass Parity & the `10 MiB` Billing Floor

Running separate `COUNT`, `SUM`, `NULL`-count, and per-column hash queries multiplies on-demand cost on small and medium lookup tables because BigQuery applies a minimum charge of `10 MiB` (`10,485,760` bytes) per referenced table per query (Formula `#5`):

$$B_{\text{billed}} = \sum_{i=1}^{k} \max\left(b_i, \quad 10\text{ MiB}\right)$$

Paired with `lakehouse_lab.medallion_model.bigquery_join_billing_floor()`:

```python
from lakehouse_lab.medallion_model import bigquery_join_billing_floor

single_pass = bigquery_join_billing_floor(table_actual_bytes=[48_000, 48_000])
ten_split_queries = bigquery_join_billing_floor(table_actual_bytes=[48_000] * 20)
```

For two `48 KB` tables (source staging vs. target), a single-pass parity query bills `20 MiB`, whereas ten separate per-column parity checks bill `200 MiB` (`10x` higher billed bytes for identical statistical evidence). Always fold Tier 2, Tier 3, and Tier 4 into **one scan per table**, and set `maximum_bytes_billed >= 52_428_800` (`50 MiB` workshop floor; `100 MiB` default).

### Why Pure `BIT_XOR` Needs `COUNT(*)` + `SUM(BIGNUMERIC)`

- **Duplicate Cancellation:** If an accidental retry inserts an identical row twice (`h1 = h2`), `h1 XOR h2 = 0`, leaving `BIT_XOR` unchanged! Adding `COUNT(*)` and `SUM(CAST(row_hash AS BIGNUMERIC))` catches duplicate injection immediately.
- **Canonicalization Rules:**
  1. Replace `NULL` with an unambiguous sentinel (or serialize via `TO_JSON_STRING(STRUCT(...))`, which encodes SQL `NULL` distinctly from `""`).
  2. Format `TIMESTAMP` explicitly in `UTC` with microsecond precision (`FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ', ts, 'UTC')`).
  3. Normalize `NUMERIC` / `BIGNUMERIC` to fixed decimal string precision (`FORMAT('%.2f', CAST(total_usd AS NUMERIC))`) and avoid hashing raw `FLOAT64` without explicit rounding (`ROUND(val, 6)`) because `-0.0` vs. `+0.0` or minor ULP differences break exact equality.

## Hands-On Lab Files

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook running wave assessment, dialect rules, `demo.sql` dry-run/execution, composite hash parity, and `10 MiB` billing-floor comparison |
| [`demo.py`](./demo.py) | CLI runner supporting `--print-plan` (`\$0` offline), `--sql-dry-run` (`\$0` live BigQuery estimate), and guarded live `us-central1` parity execution |
| [`demo.sql`](./demo.sql) | Single-pass 4-tier parity SQL (`INFORMATION_SCHEMA.COLUMNS` schema parity + `COUNT`/`SUM`/`BIT_XOR`/`SUM(hash)` + diff primary-key extraction) |
| [`exercise.py`](./exercise.py) · [`exercise.sql`](./exercise.sql) | Implement `evaluate_table_parity()` (handling duplicate-row XOR cancellation + tolerance + wave assignment) and complete the partition-level parity query |
| [`solution.py`](./solution.py) · [`solution.sql`](./solution.sql) | Complete reference implementation passing all parity, duplicate-detection, and SQL guardrail checks |

## Running the Lab

```bash
# 1. Offline plan & static SQL guardrail verification ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.1_migration_assessment_sql_translator_and_parity_validation/demo.py --print-plan

# 2. Verify exercise stub raises NotImplementedError until implemented
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.1_migration_assessment_sql_translator_and_parity_validation/exercise.py --print-plan

# 3. Run reference solution offline plan (or omit --print-plan for guarded LIVE-CORE execution)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.1_migration_assessment_sql_translator_and_parity_validation/solution.py --print-plan
```

## Official Documentation References

- [BigQuery Migration Service: Assessment overview](https://docs.cloud.google.com/bigquery/docs/migration-assessment)
- [BigQuery Batch SQL Translator](https://docs.cloud.google.com/bigquery/docs/batch-sql-translator)
- [BigQuery Interactive SQL Translator](https://docs.cloud.google.com/bigquery/docs/interactive-sql-translator)
- [BigQuery Data Validation Tool and schema introspection](https://docs.cloud.google.com/bigquery/docs/information-schema-columns)
- [Register existing Apache Iceberg tables in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/register-table)
- [External metastore migration to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration)

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
