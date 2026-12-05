# Lesson 03.2 — Autonomous Embeddings, `CREATE AI INDEX` & `AI.SIMILARITY`

> **Module:** [`03_embeddings_vector_search_and_rag`](../README.md) · **Vertical:** Capital Markets & Equity Research (`capital_markets_filings`, `v_bbc_articles` over `bigquery-public-data.bbc_news.fulltext`)
>
> **Estimated Time:** 45 minutes · **Level:** L300 Applied BigQuery AI · **Cost Guard:** `--print-plan` (`0 USD`) · `--sql-dry-run` (`0 USD`) · Live Guarded (`>= 50 MiB` cap)
>
> **Reference Hubs:** [Lecture 03](../../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [ADR 03](../../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Financial news wires and SEC 8-K/10-K filings arrive continuously throughout market hours. When teams maintain embeddings manually via nightly batch jobs, analysts miss breaking disclosures for up to `24` hours—and backfilling millions of rows via ad-hoc SQL scripts creates fragile orchestration pipelines.

BigQuery solves continuous semantic freshness through two managed primitives alongside zero-index pairwise scoring: **Autonomous Embedding Generation** (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS (asynchronous = TRUE)`), which keeps an explicit embedding column synchronized on every `INSERT` or `MERGE`, and **`CREATE AI INDEX`** (Preview), which manages both vectorization and indexing transparently across `AUTO COLUMNS` or `1..50` `STRING` columns on standard tables—scaling from `1M` rows on-demand up to **`100M` rows** under a `BACKGROUND` slot reservation.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. **Provision Autonomous Embedding Tables:** Declare `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS (asynchronous = TRUE)` columns so newly ingested research filings embed automatically without external schedulers.
2. **Operate `CREATE AI INDEX` at Scale:** Choose between `AUTO COLUMNS` and `1..50` explicit `STRING` columns on standard tables, size capacity (`1M` on-demand vs. `100M` with a `BACKGROUND` reservation), monitor `gc_` background jobs and `INFORMATION_SCHEMA.AI_INDEXES*`, and decommission indexes cleanly with `DROP AI INDEX`.
3. **Enforce Mutual Exclusivity & Pairwise Checks:** Separate `CREATE AI INDEX` tables from `CREATE VECTOR INDEX` and autonomous-embedding tables, catch DDL collisions early with `bq_ai_lab.sql_guard`, and apply GA `AI.SIMILARITY` for lightweight zero-index deduplication.

## 🧠 Intuition First

### Async Freshness Lag vs. Zero-Index Pairwise Scaling (`AI.SIMILARITY`)

- **What it does:** Decouples write latency from embedding compute (`asynchronous = TRUE` and `gc_` background jobs) so market inserts finish immediately while BigQuery populates semantic vectors asynchronously in the background.
- **Why you care:** Ad-hoc zero-index similarity (`AI.SIMILARITY`) scales quadratically $O(N^2)$ across all document pairs—ideal for deduplicating `50` breaking earnings headlines (`1,225` pairs), but prohibitive at `100,000` filings (`5` billion pairs). Managed `CREATE AI INDEX` and autonomous columns amortize embedding work once per inserted row (`O(N)` writes) and keep query latency sub-second.
- **Knob to turn:** Use `AI.SIMILARITY` when comparing `< 1,000` inline pairs; switch to autonomous embeddings when downstream SQL needs direct access to `ARRAY<FLOAT64>` vectors + `AI.SEARCH`; switch to `CREATE AI INDEX` (with a `BACKGROUND` reservation above `1M` rows) when you want turnkey managed semantic search across `1..50` `STRING` columns without managing vector columns manually.
- **Operational formulas:**

$$P_{\text{pairs}}(N) = \frac{N(N - 1)}{2}, \qquad \text{Coverage} = 100 \cdot \frac{N_{\text{indexed}}}{N_{\text{total}}}$$

- **Python intuition:**

```python
def pairwise_checks(n_docs: int) -> int:
    return n_docs * (n_docs - 1) // 2

print(pairwise_checks(50), pairwise_checks(100_000))  # 1,225 vs. 4,999,950,000
```

- **Worked example (Filing Freshness & Capacity Planning):** An equity desk ingests `4,000` news articles daily into a corpus of `2.4M` historical items. Because `2.4M > 1M`, on-demand `CREATE AI INDEX` hits the `1M`-row ceiling; assigning a BigQuery `BACKGROUND` slot reservation lifts the ceiling to `100M` rows. Background refresh jobs appear in `region-US.INFORMATION_SCHEMA.JOBS_BY_PROJECT` with `STARTS_WITH(job_id, 'gc_')`, and `INFORMATION_SCHEMA.AI_INDEXES` tracks build status and coverage percentage.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Linear Algebra for Embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Embeddings Track (`08-embeddings`)](../../../../learning/08-embeddings/README.md) · [Vector Indexes and ANN (`08/05`)](../../../../learning/08-embeddings/05_vector_indexes_and_ann.ipynb)

## 🏛️ Separate-Table Indexing & Background Job Topology

```mermaid
flowchart TB
    subgraph Source["Capital Markets Ingestion"]
        SRC["capital_markets_filings and v_bbc_articles"]
    end

    subgraph TableA["Table A - Autonomous Embeddings Path"]
        TA["demo_03_2_filings_auto_emb - GENERATED ALWAYS AS AI.EMBED STORED"]
        Q1["AI.SEARCH over body_text plus Direct Vector Access"]
    end

    subgraph TableB["Table B - Managed AI Index Path"]
        TB["demo_03_2_bbc_ai_idx_corpus - Standard Table Only"]
        IDX["CREATE AI INDEX - AUTO COLUMNS or 1..50 STRING Cols"]
        JOBS["region-US INFORMATION_SCHEMA.JOBS - STARTS_WITH job_id gc_"]
        META["INFORMATION_SCHEMA.AI_INDEXES and AI_INDEX_COLUMNS"]
    end

    subgraph Inline["Zero-Index Ad-Hoc Pairwise Check"]
        SIM["AI.SIMILARITY GA - Inline Deduplication and Drift Checks"]
    end

    SRC --> TA --> Q1
    SRC --> TB --> IDX
    IDX --> JOBS
    IDX --> META
    SRC --> SIM
```

## 🔍 Architecture Deep Dive

### 1. Autonomous Embeddings vs. `CREATE AI INDEX` vs. `AI.SIMILARITY`

| Dimension | Autonomous Embeddings | `CREATE AI INDEX` *(Preview)* | `AI.SIMILARITY` *(GA)* |
| :--- | :--- | :--- | :--- |
| **Table Requirement** | Standard table with `GENERATED ALWAYS AS (AI.EMBED(...)) STORED` | Standard tables only (not external/BigLake/views) | Any table, view, or inline literal |
| **Column Scope** | One generated `STRUCT<result ARRAY<FLOAT64>, status STRING>` column per source column | `AUTO COLUMNS` or `1..50` explicit `STRING` columns | Pairwise `(content_1, content_2)` scalar expression |
| **Scale Ceiling** | Asynchronous background generation on inserts/merges | `1M` rows on-demand; **`100M` rows** with `BACKGROUND` slot reservation | Best for `< 10,000` inline rows / small dedup windows |
| **Coexistence Rule** | Mutually exclusive with `CREATE AI INDEX` on the same table | Mutually exclusive with `CREATE VECTOR INDEX` and autonomous embeddings on the same table | No index required; coexists with any table |
| **Observability** | `status` field inside generated struct + async jobs | `INFORMATION_SCHEMA.AI_INDEXES`, `AI_INDEX_COLUMNS`, `STARTS_WITH(job_id, 'gc_')` | Standard query job stats |
| **Teardown** | `DROP TABLE` (or `ALTER TABLE DROP COLUMN`) | `DROP AI INDEX IF EXISTS <idx> ON <table>` | Stateless (no DDL) |

### 2. Operational Monitoring with `gc_` Background Jobs & `INFORMATION_SCHEMA`

1. **Inspecting Index Health:** Query `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.AI_INDEXES` and `INFORMATION_SCHEMA.AI_INDEX_COLUMNS` to confirm `index_status`, indexed `STRING` columns, and refresh cadence.
2. **Tracking Background Slot Burn:** Query `` `region-${BQ_LOCATION}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT `` filtering `WHERE STARTS_WITH(job_id, 'gc_')` to monitor asynchronous indexing slot milliseconds and detect reservation contention before `coverage_percentage` lags behind ingestion.
3. **Clean Lifecycle Decommissioning:** Remove obsolete managed indexes cleanly using `DROP AI INDEX IF EXISTS index_name ON project.dataset.table` so background `gc_` maintenance jobs stop immediately.

### 3. FinOps, Reservation Sizing & Coexistence Checklist

| Operational Knob | Concrete Threshold / Rule | Production Impact |
| :--- | :--- | :--- |
| **On-Demand Row Cap** | `<= 1,000,000` rows per AI-indexed table | Free of reservation management for pilot desks and curated 10-K/8-K corpora. |
| **Enterprise `BACKGROUND` Reservation** | Up to `100,000,000` rows per AI-indexed table | Isolates asynchronous `gc_` embedding maintenance from interactive analyst query pools. |
| **Column Scope (`AUTO COLUMNS` vs. Explicit)** | `1..50` `STRING` columns max | Explicit column lists (`(title, body_text)`) avoid burning embedding tokens on UUIDs, ticker codes, or raw HTML blobs. |
| **Pairwise `AI.SIMILARITY` Window** | Keep inline self-joins `< 100` rows (`< 4,950` pairs) | Prevents accidental quadratic token blowups on daily news-wire deduplication runs. |
| **Separate-Table Contract** | Table A (`GENERATED ALWAYS`) != Table B (`CREATE AI INDEX`) | Eliminates `AI_INDEX_MUTUAL_EXCLUSION` DDL errors and keeps vector-export pipelines decoupled from managed AI search. |

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Error Signature | Production Remediation |
| :--- | :--- | :--- |
| **Mutual Exclusivity Collision (Break-It Lab)** | Running `CREATE AI INDEX` on a table that already carries `CREATE VECTOR INDEX` or an autonomous `GENERATED ALWAYS AS (AI.EMBED(...))` column is rejected by BigQuery DDL and caught statically by `bq_ai_lab.sql_guard` (`AI_INDEX_MUTUAL_EXCLUSION`). | Always isolate `CREATE AI INDEX` on dedicated tables (`Table B`), separate from `CREATE VECTOR INDEX` or autonomous-embedding tables (`Table A`). |
| **Running `CREATE AI INDEX` on a View or External Table** | DDL fails because `CREATE AI INDEX` supports standard native BigQuery tables only. | Materialize curated views (`v_bbc_articles`) into a standard table first (`CREATE OR REPLACE TABLE ... AS SELECT ...`). |
| **Exceeding `1M` Rows Without `BACKGROUND` Reservation** | On-demand indexing halts at the `1M`-row limit, leaving newer rows unindexed. | Assign a BigQuery `BACKGROUND` slot reservation to scale up to `100M` rows and alert when `gc_` jobs queue. |
| **Inserting Without Explicit Column List into Autonomous Table** | `INSERT INTO auto_tbl SELECT *` fails because generated columns cannot receive explicit values. | List source columns explicitly in `INSERT INTO auto_tbl (doc_id, ticker, filing_type, section_name, body_text)`. |

## ✅ Expected Outputs & Exercise Acceptance Criteria

1. **Demo (`demo.sql` / `demo.py` / `demo.ipynb`):** Creates `demo_03_2_filings_auto_emb` (autonomous embedding column) and separate standard tables `demo_03_2_bbc_ai_idx_corpus` (`CREATE AI INDEX` on explicit `STRING` columns) and `demo_03_2_filings_auto_cols_idx` (`AUTO COLUMNS`), queries `INFORMATION_SCHEMA.AI_INDEXES*` and `gc_` background jobs, executes GA `AI.SIMILARITY` pairs, and confirms `bq_ai_lab.sql_guard` blocks same-table mutual-exclusivity violations.
2. **Exercise (`exercise.sql` / `exercise.py`):** Implement `build_autonomous_and_ai_index_tables(cfg)` using disjoint tables for autonomous embeddings vs. `CREATE AI INDEX (... AUTO COLUMNS)` and run a bounded `AI.SIMILARITY` filing deduplication query.
3. **Verification Checklist:**
   - `--print-plan` exits `0` with `0` guardrail errors on valid DDL and confirms `AI_INDEX_MUTUAL_EXCLUSION` fires on the Break-It conflict probe.
   - `AI.SIMILARITY` scores land strictly in `[-1.0, 1.0]` with related margin commentary outranking unrelated regulatory disclosures.
   - All newly created tables and indexes are registered in `bq_ai_lab.ledger` for clean teardown, and temporary demo AI indexes demonstrate `DROP AI INDEX IF EXISTS`.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge live-first notebook provisioning separate autonomous-embedding and `CREATE AI INDEX` tables, inspecting `INFORMATION_SCHEMA.AI_INDEXES*` + `gc_` jobs, running `AI.SIMILARITY`, and demonstrating the mutual-exclusivity Break-It guard. |
| [`demo.sql`](./demo.sql) | Clean SQL (`demo_03_2_*` namespace) covering autonomous embeddings, `CREATE AI INDEX` (`1..50` `STRING` cols & `AUTO COLUMNS`), `DROP AI INDEX`, `INFORMATION_SCHEMA` telemetry, `gc_` jobs, and `AI.SIMILARITY`. |
| [`demo.py`](./demo.py) | Live-first CLI (`--print-plan`, `--sql-dry-run`, default live execution with Preview fallback and Break-It `sql_guard` verification). |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: provision separate autonomous-embedding and `AUTO COLUMNS` AI-index tables and write an `AI.SIMILARITY` filing deduplication query. |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Complete reference solution (`solution_03_2_*` namespace) with deterministic assertions on `sql_guard` mutual-exclusivity enforcement and `AI.SIMILARITY` scores. |

```bash
# 1. Inspect rendered SQL and Break-It mutual-exclusivity check offline (0 USD)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.2_autonomous_embeddings_and_ai_indexes/demo.py --print-plan

# 2. Run free live BigQuery SQL dry-run byte estimate
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.2_autonomous_embeddings_and_ai_indexes/demo.py --sql-dry-run

# 3. Execute live against BigQuery with 50 MiB+ billing cap
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.2_autonomous_embeddings_and_ai_indexes/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Page | Relevance to This Lesson |
| :--- | :--- |
| [Autonomous Embedding Generation](https://docs.cloud.google.com/bigquery/docs/autonomous-embedding-generation) | Declaring `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` columns. |
| [AI Index Overview](https://docs.cloud.google.com/bigquery/docs/ai-index-overview) | Architecture, standard-table requirement, `1M`/`100M` `BACKGROUND` scaling, and mutual-exclusivity rules. |
| [Create and Manage AI Indexes](https://docs.cloud.google.com/bigquery/docs/ai-index) | DDL syntax for `CREATE AI INDEX` (`AUTO COLUMNS` vs. explicit columns) and `DROP AI INDEX`. |
| [`INFORMATION_SCHEMA.AI_INDEXES`](https://docs.cloud.google.com/bigquery/docs/information-schema-ai-indexes) | Inspecting managed AI index status, refresh timestamps, and base table bindings. |
| [`INFORMATION_SCHEMA.AI_INDEX_COLUMNS`](https://docs.cloud.google.com/bigquery/docs/information-schema-ai-index-columns) | Auditing the `STRING` columns covered by each managed AI index. |
| [`AI.SIMILARITY` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-similarity) | Zero-index scalar semantic similarity for inline deduplication and drift validation. |
| [`AI.EMBED` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-embed) | Underlying embedding expression inside autonomous generated columns. |
| [`AI.SEARCH` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search) | Downstream semantic search operator consuming autonomous embeddings or AI indexes. |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
