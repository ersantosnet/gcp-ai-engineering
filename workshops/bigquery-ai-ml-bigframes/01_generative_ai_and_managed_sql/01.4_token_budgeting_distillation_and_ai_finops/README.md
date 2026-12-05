# Lesson 01.4 — Token Budgeting (`AI.COUNT_TOKENS`), Distillation (`MINIMIZE_COST`) & AI FinOps

**Module:** [Module 01 — Generative AI & Managed SQL](../README.md)
**Industry Vertical:** Retail & Global E-Commerce (`bq_ai_workshop.v_ecommerce_products`, `bq_ai_workshop.retail_multilingual_reviews`)
**Runtime Contract:** BigQuery (`US`), `AI.COUNT_TOKENS`, `AI.EMBED`, `optimization_mode => 'MINIMIZE_COST'`, `bq_ai_lab.pricing` + `maximum_bytes_billed >= 50 MiB`
**Companion Hubs:** [Lecture 01](../../lectures/01_generative_ai_and_managed_sql.md) · [ADR 01](../../architectures/01_genai_sql_and_model_routing_adr.md) · [Cheatsheet 01](../../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Cheatsheet 06](../../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

A single unguarded SQL query calling `AI.GENERATE` across 500,000 retail rows can accumulate two very different cloud bills simultaneously: BigQuery storage scan charges (`USD 6.25/TiB` with a `10 MiB` minimum per referenced table) and Vertex AI input/output token charges that scale linearly with prompt verbosity and cardinality. Without pre-flight observability, teams routinely pay `5x` to `20x` more than necessary—either by re-generating identical category descriptions across duplicate SKUs or by invoking an LLM row-by-row on tasks eligible for embedding-backed distillation.

This lesson turns BigQuery AI into a **predictable FinOps discipline** using four levers:

1. **Free Dry-Run + `10 MiB`/Table Floor Accounting:** Estimate bytes scanned for `USD 0.00` before execution and enforce `maximum_bytes_billed >= 50 MiB` (`52,428,800` bytes) so multi-table joins never fail unexpectedly while runaway table scans stop dead.
2. **Pre-Flight Token Audits (`AI.COUNT_TOKENS`):** Measure exact prompt token volume on a bounded slice before running full-table inference, then convert counts into itemized USD projections with `bq_ai_lab.pricing.estimate_workload_cost()`.
3. **CTE Deduplication Before Inference:** Run `SELECT DISTINCT category, department` prior to `AI.GENERATE` and `JOIN` results back to the fact table, cutting redundant LLM calls by `100x+` on repeated catalog dimensions.
4. **Embedding-Backed Distillation (`optimization_mode => 'MINIMIZE_COST'`):** Exclusive to `AI.IF` and `AI.CLASSIFY` when `embeddings => ...` are provided. BigQuery empirically enforces a **hard `>= 1,600`-row runtime floor** (`Requires at least 1,600 rows`) and recommends **`~3,000+` rows** in production so the teacher-student distilled classifier achieves high fidelity.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Measure exact prompt token budgets with `AI.COUNT_TOKENS(...).result` (`STRUCT<result INT64, full_response JSON>`) prior to running `AI.GENERATE` across retail tables.
2. Combine BigQuery dry-run byte estimates, the `10 MiB` per-table billing floor, and `bq_ai_lab.pricing.estimate_workload_cost()` into a pre-execution FinOps gate.
3. Apply CTE deduplication (`SELECT DISTINCT ...`) to collapse redundant generative SQL calls before joining enriched attributes back to large fact tables.
4. Configure `optimization_mode => 'MINIMIZE_COST'` strictly on `AI.IF` and `AI.CLASSIFY` with precomputed `embeddings => ...` columns and account for both the empirically verified `1,600`-row hard runtime floor and the `~3,000+` recommended distillation scale.

## 🧠 Intuition First

### Dual-Bill FinOps Model & Distillation Break-Even

- **What it does:** Combines BigQuery's on-demand scan billing (`10 MiB` minimum per referenced table) with Vertex AI token spend and quantifies the break-even savings of `MINIMIZE_COST` distillation over $N$ rows.
- **Why you care:** On small-to-medium tables (`< 100 MiB`), BigQuery scan cost is fractions of a penny while LLM tokens represent `> 99%` of spend. Conversely, joining 5 small lookup tables with a `10 MiB` byte cap crashes immediately because $5 \times 10\text{ MiB} = 50\text{ MiB}$. For high-volume binary or categorical columns (`~3,000+` rows), `MINIMIZE_COST` with precomputed embeddings slashes per-row LLM spend dramatically.
- **Knob to turn:** Set `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default), deduplicate repeated keys in a CTE before `AI.GENERATE`, and attach `embeddings => col_embedding, optimization_mode => 'MINIMIZE_COST'` to `AI.IF`/`AI.CLASSIFY` once $N \ge 3{,}000$.
- **Formula:**

$$C_{\text{total}} = \frac{\max\left(B_{\text{scan}}, \quad 10\text{ MiB} \cdot T_{\text{ref}}\right)}{2^{40}} \cdot 6.25 + \frac{N_{\text{in}} \cdot R_{\text{in}} + N_{\text{out}} \cdot R_{\text{out}}}{10^{6}}$$

$$\text{Distillation Savings} = 1 - \frac{N_{\text{teacher}} \cdot c_{\text{llm}} + (N - N_{\text{teacher}}) \cdot c_{\text{distill}}}{N \cdot c_{\text{llm}}}$$

- **Python intuition:**

```python
import numpy as np

# Compare direct LLM calls vs deduplicated CTE vs MINIMIZE_COST distillation on 50,000 rows
n_rows, distinct_cats, teacher_rows = 50_000, 26, 3_000
dedup_reduction_pct = 100.0 * (1.0 - distinct_cats / n_rows)           # 99.95% fewer calls
distill_savings_pct = 100.0 * (1.0 - (teacher_rows + 0.03 * (n_rows - teacher_rows)) / n_rows)
# distill_savings_pct ~ 91.2% reduction on unique-text classification
```

- **Worked example:** Consider `50,000` e-commerce products spanning `26` distinct `(department, category)` pairs plus `50,000` unique customer reviews (`200` input tokens/row):
  - **Merchandising tag per category:** Deduplicating in a CTE reduces `AI.GENERATE` calls from `50,000` down to `26` (`99.95%` cost reduction).
  - **Binary refund-intent filter on unique reviews:** Precomputing `text-embedding-005` vectors once and calling `AI.IF(..., embeddings => review_embedding, optimization_mode => 'MINIMIZE_COST')` invokes Gemini on a `~3,000`-row teacher sample and distills the remaining `47,000` rows locally (`> 90%` cost reduction vs. full-table LLM inference).
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Tokens in Production (`07/05`)](../../../../learning/07-tokenization/05_tokens_in_production.ipynb) · [Caching, Layout & Cost (`12/05`)](../../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb)

## Architecture & FinOps Control Loop

```mermaid
flowchart LR
    SQL["Candidate AI SQL Query"] --> G1["bq_ai_lab.sql_guard - Syntax and MINIMIZE_COST Check"]
    G1 --> G2["dry_run_query - Bytes Scanned and 10 MiB Floor"]
    G2 --> G3["AI.COUNT_TOKENS on Sample Slice"]
    G3 --> G4["bq_ai_lab.pricing.estimate_workload_cost USD"]
    G4 --> Decide{"Within FinOps Budget?"}
    Decide -->|"No - Repeated Keys"| Dedup["Refactor with CTE SELECT DISTINCT"]
    Decide -->|"No - 3000+ Unique Rows"| Distill["Add embeddings and MINIMIZE_COST"]
    Decide -->|"Yes"| Exec["execute_query_guarded >= 50 MiB Cap"]
```

### Cost-Optimization Pattern Comparison

| Technique | Applicable Operators | Minimum Scale | Savings Mechanism |
| :--- | :--- | :---: | :--- |
| **Pre-Flight `AI.COUNT_TOKENS`** | All Gemini scalar/TVF calls | Any | Exposes bloated prompts and runaway string columns before paying for completion tokens |
| **CTE Deduplication (`SELECT DISTINCT`)** | `AI.GENERATE`, `AI.TRANSLATE`, `AI.CLASSIFY` | Repeated keys | Evaluates LLM once per unique entity, then joins back to fact rows |
| **Model Tier Downgrade** | `AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE` | Any | Switches routine triage from `gemini-4-argon` / `gemini-3.8-flash` to `gemini-3.5-flash-lite` |
| **`optimization_mode => 'MINIMIZE_COST'`** | **Strictly `AI.IF` & `AI.CLASSIFY` with `embeddings =>`** | `>= 1,600` hard floor (`~3,000+` rec.) | Labels teacher subset with Gemini and predicts remaining rows via distilled embedding classifier |
| **Byte Billing Guardrail (`>= 50 MiB`)** | All BigQuery queries | Any | Prevents accidental full scans while accommodating `10 MiB`/table floors on multi-table joins |

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **`MINIMIZE_COST` on `AI.GENERATE`** | `AI.GENERATE('...', optimization_mode => 'MINIMIZE_COST')` | Blocked by `bq_ai_lab.sql_guard` (`MINIMIZE_COST_UNSUPPORTED_FUNCTION`). Use `MINIMIZE_COST` exclusively on `AI.IF` and `AI.CLASSIFY`. |
| **`MINIMIZE_COST` Without `embeddings =>`** | `AI.CLASSIFY(review_text, ['a', 'b'], optimization_mode => 'MINIMIZE_COST')` | Blocked by `bq_ai_lab.sql_guard` (`MINIMIZE_COST_REQUIRES_EMBEDDINGS`). Supply a precomputed `embeddings => review_embedding` column. |
| **Sub-50 MiB Query Cap on Joins** | `BqAiConfig(project_id="...", max_bytes_billed=10_000_000)` | Rejected by `BqAiConfig` and `execute_query_guarded` (`MIN_BYTES_BILLED = 52_428_800`). Respect the `10 MiB`/table floor across joins. |
| **Treating `AI.COUNT_TOKENS` as Scalar INT64 (or `.total_tokens`)** | `SUM(AI.COUNT_TOKENS(text))` or `.total_tokens` | Fails BigQuery compilation because `AI.COUNT_TOKENS` returns `STRUCT<result INT64, full_response JSON>`. Always select `.result` and inspect `.full_response` when debugging `NULL` counts. |
| **Invoking `MINIMIZE_COST` Below `1,600` Rows** | Running `optimization_mode => 'MINIMIZE_COST'` on `LIMIT 6` or pushing `LIMIT 10` below `AI.CLASSIFY` | Fails at runtime with `400 Fail to apply cost optimizations because the number of rows to process is too small. Requires at least 1,600 rows`. Only enable `MINIMIZE_COST` when `>= 1,600` rows (`~3,000+` recommended) reach the operator, and avoid unguarded outer `LIMIT` pushdown. |
| **Inline `CASE` (`$case_with_value`) in `AI.CLASSIFY` String Prompt** | Passing a CTE column built via `CASE x WHEN ...` as a plain `STRING` into `AI.CLASSIFY` | BigQuery inlines CTE expressions and rejects `$case_with_value` inside a string `AI.CLASSIFY` prompt. Use a lookup-table `JOIN` and/or pass a `STRUCT` prompt `('Classify:', col)`. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook running `AI.COUNT_TOKENS`, CTE deduplication, `MINIMIZE_COST` with `AI.EMBED`, `bq_ai_lab.pricing` FinOps chart (`dpi=100`), and Break-It checks |
| [`demo.sql`](./demo.sql) | End-to-end FinOps SQL demo (`AI.COUNT_TOKENS` audit, CTE deduplicated catalog enrichment, and embedding-backed `MINIMIZE_COST` classification) |
| [`demo.py`](./demo.py) | Live-first Python CLI supporting `--print-plan`, `--sql-dry-run`, and guarded live execution with itemized USD projection |
| [`exercise.sql`](./exercise.sql) | Guided SQL FinOps challenge auditing prompt tokens on `support_tickets` and adding embedding-backed `MINIMIZE_COST` filtering |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until token budgeting and `MINIMIZE_COST` distillation are completed |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution with `AI.COUNT_TOKENS`, deduplicated `AI.GENERATE`, and `MINIMIZE_COST` + `embeddings =>` |
| [`solution.py`](./solution.py) | Complete Python reference solution with FinOps budget assertions |

```bash
# 1. Offline rendered SQL, guardrail checks, and FinOps cost model
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.4_token_budgeting_distillation_and_ai_finops/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run byte estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.4_token_budgeting_distillation_and_ai_finops/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.4_token_budgeting_distillation_and_ai_finops/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Pre-Flight Token Audit (`Statement 1`):** Calls `AI.COUNT_TOKENS(CONCAT(...), endpoint => 'gemini-3.8-flash')` on a bounded slice of `retail_multilingual_reviews`, aggregating `SUM(token_info.result)`, `AVG(token_info.result)`, and `MAX(token_info.result)` directly from the `STRUCT<result INT64, full_response JSON>` return value.
2. **CTE Deduplication Before Inference (`Statement 2`):** Isolates `SELECT DISTINCT department, category` inside a CTE, calls `AI.GENERATE` once per unique retail taxonomy node (`gemini-3.5-flash-lite` with `max_output_tokens: 40`), and joins the generated positioning tagline back onto all matching SKUs—eliminating duplicate LLM invocations on repeated dimension keys.
3. **Embedding-Backed Distillation (`Statement 3`):** Synthesizes `1,700` rows (safely above BigQuery's empirically verified `1,600`-row minimum floor) with deterministic 8-dim `ARRAY<FLOAT64>` embeddings, feeds `embeddings => review_embedding, optimization_mode => 'MINIMIZE_COST'` into `AI.CLASSIFY`, and aggregates via `GROUP BY expected_category, distilled_category` so BigQuery's optimizer cannot push `LIMIT` below the distillation operator. In `demo.py` and `demo.ipynb`, live execution falls back cleanly to standard `AI.CLASSIFY` on `retail_multilingual_reviews` if distillation quota throttles.
4. **Programmatic FinOps Budget Gate (`demo.py`):** Uses `bq_ai_lab.pricing.estimate_workload_cost()` to print an itemized USD breakdown across BigQuery bytes billed (`10 MiB`/table floor, `USD 6.25/TiB`), Vertex AI input/output tokens, and embedding tokens before executing live queries.
5. **Visual FinOps Comparison (`demo.ipynb`):** Plots direct `gemini-4-argon` vs. `gemini-3.8-flash` vs. `gemini-3.5-flash-lite` vs. `MINIMIZE_COST` distillation spend across `1,000` to `100,000` rows at `dpi=100` so teams can read the break-even curve directly.

### Production FinOps Governance & Chargeback Checklist

- **Enforce Two-Stage CI Gates:** Pair `bq_ai_lab.sql_guard.validate_sql_guardrails()` (blocking unsupported `MINIMIZE_COST` calls and missing `embeddings =>` arguments at PR time) with live `dry_run_query()` byte inspection before approving scheduled queries.
- **Track Token Spend by Business Domain:** Label BigQuery jobs (`labels={"workshop": "bq_ai", "module": "01_finops", "cost_center": "retail"}`) and archive daily `INFORMATION_SCHEMA.JOBS_BY_PROJECT` `total_bytes_billed` alongside `AI.COUNT_TOKENS` prompt totals for accurate team chargebacks.
- **Reuse Materialized Embeddings Across Workloads:** Precomputing `text-embedding-005` vectors once into a persistent table powers both `MINIMIZE_COST` distillation here (Module `01.4`) and vector search / RAG pipelines in Module `03`, amortizing embedding spend across multiple downstream products.
- **Respect the `10 MiB`/Table Scan Floor:** Whenever a query references `T` distinct tables or views, BigQuery bills at least `10 MiB * T` even if `LIMIT 5` returns five rows; always set `maximum_bytes_billed >= 50 MiB` (`52,428,800` bytes) on multi-table joins.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, verify every FinOps guardrail:

- [ ] Extracts `.result` (from `STRUCT<result INT64, full_response JSON>`) on `AI.COUNT_TOKENS(...)` rather than summing the `STRUCT` directly or dereferencing a nonexistent `.total_tokens` field.
- [ ] Applies `SELECT DISTINCT` deduplication in a CTE before invoking `AI.GENERATE` on repeated `product_area` / `customer_tier` keys.
- [ ] Uses `optimization_mode => 'MINIMIZE_COST'` strictly on `AI.IF` or `AI.CLASSIFY` paired with a precomputed `embeddings => ...` column—never on `AI.GENERATE` or `AI.SCORE`.
- [ ] Enforces `maximum_bytes_billed >= 52_428_800` (`50 MiB`) and logs a structured USD estimate via `bq_ai_lab.pricing.estimate_workload_cost()`.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| `AI.COUNT_TOKENS` Reference | [`AI.COUNT_TOKENS` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-count-tokens) |
| Controlling GenAI Costs | [Control Generative AI Costs in BigQuery](https://docs.cloud.google.com/bigquery/docs/control-genai-costs) |
| Optimizing AI Functions (`MINIMIZE_COST`) | [Optimize AI Functions with Distillation](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
