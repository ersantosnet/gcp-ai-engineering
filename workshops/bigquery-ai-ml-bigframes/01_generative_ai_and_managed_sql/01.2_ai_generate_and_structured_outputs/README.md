# Lesson 01.2 — `AI.GENERATE`, Typed Scalars & Structured Outputs

**Module:** [Module 01 — Generative AI & Managed SQL](../README.md)
**Industry Vertical:** Retail & Global E-Commerce (`bq_ai_workshop.v_ecommerce_products`, `bq_ai_workshop.retail_multilingual_reviews`)
**Runtime Contract:** BigQuery (`US`), Vertex AI `global` endpoints (`gemini-3.8-flash`, `gemini-3.5-flash-lite`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 01](../../lectures/01_generative_ai_and_managed_sql.md) · [ADR 01](../../architectures/01_genai_sql_and_model_routing_adr.md) · [Cheatsheet 01](../../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Free-form text answers from a large language model are difficult to join, aggregate, or validate inside a relational retail warehouse. When an e-commerce merchandising team extracts fabric composition, target season, eco-claim flags, and estimated return risk from 50,000 product listings, writing brittle `REGEXP_EXTRACT` parsers over prose guarantees schema breakage in production.

BigQuery solves this at the SQL engine layer through three complementary generative interfaces:

1. **Constrained `AI.GENERATE(..., output_schema => '...')`:** Compiles your SQL field list directly into Gemini's constrained JSON decoder and returns a strongly typed BigQuery `STRUCT` alongside `status` and `full_response`.
2. **Typed Scalar Shortcuts (`AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`):** Emit strict primitive SQL types directly inside `SELECT` expressions without boilerplate schema strings.
3. **Table-Valued Batch Generators (`AI.GENERATE_TABLE` and `AI.GENERATE_TEXT`):** Bind to a governed remote `MODEL` inside the `FROM` clause, expanding structured attributes directly into top-level relational columns for downstream joins and BI dashboards.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Choose between `AI.GENERATE`, typed scalar generators (`AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`), and table-valued generators (`AI.GENERATE_TABLE`, `AI.GENERATE_TEXT`) using BigQuery's function-selection decision matrix.
2. Enforce strict BigQuery output schemas via `output_schema => 'field TYPE, ...'` and deterministic decoding controls via `model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 160}}'`.
3. Protect multi-thousand-row batch queries from silent partial failures by auditing the per-row `.status` field (`status = ''` vs. error string) on `AI.GENERATE` outputs and routing failures to a dead-letter retry table (noting that `max_error_ratio` applies to managed operators `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, and `AI.AGG` in Lesson `01.3`).
4. Combine `AI.GENERATE` structured extraction with optional Google Search grounding via `model_params` when external retail or product verification is required.

## 🧠 Intuition First

### Constrained Decoding & Per-Row `.status` Fault Isolation

- **What it does:** Constrains the model's next-token probability distribution at every decoding step to tokens that keep the partial output syntactically valid against your `output_schema`, while `AI.GENERATE` reports per-row transient failures inline in `.status` instead of aborting the whole query (`max_error_ratio` governs failure ceilings on managed analytical operators `AI.IF`/`AI.CLASSIFY`/`AI.SCORE`/`AI.AGG` in Lesson `01.3`).
- **Why you care:** Without constrained decoding, a 1% malformed-JSON rate breaks downstream `INT64` casts on 1,000 out of 100,000 products. Without per-row `.status` isolation and dead-letter replay, a single safety-filtered or rate-limited row either fails an all-or-nothing pipeline or leaks silent `NULL` values into downstream revenue dashboards.
- **Knob to turn:** Set `temperature` near `0.0–0.1` for extraction, cap `max_output_tokens` tightly to prevent runaway completions, and partition results on `enriched.status = ''` (success mart) vs. `enriched.status != ''` (dead-letter replay queue).
- **Formula:**

$$P(\text{batch within error budget } r_{\max}) = \sum_{k=0}^{\lfloor r_{\max} \cdot N \rfloor} \binom{N}{k} p_{\text{err}}^{k} (1 - p_{\text{err}})^{N - k}$$

- **Python intuition:**

```python
import math

# Batch of N=200 rows, per-row transient error rate p=0.01, replay budget r_max=0.05 (<= 10 retries)
n, p, max_fail = 200, 0.01, 10
p_strict = (1 - p) ** n  # ~13.4% chance of zero row-level errors across 200 rows
p_tolerant = sum(math.comb(n, k) * (p**k) * ((1 - p) ** (n - k)) for k in range(max_fail + 1))
# p_tolerant > 99.99% batch stays inside 5% retry budget; filter `status != ''` to replay failed rows
```

- **Worked example:** On a `200`-row retail enrichment run with a `1%` transient row-level error rate, an all-or-nothing job with zero error tolerance completes cleanly only `13.4%` of the time. By capturing per-row `.status` from `AI.GENERATE` (and enforcing a `<= 5%` dead-letter alert threshold, or `max_error_ratio => 0.05` on managed `AI.IF`/`AI.CLASSIFY` operators in Lesson `01.3`), `> 99.99%` of runs stay within budget—persisting all `~198` successful rows and replaying only the `~2` rows where `status != ''`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Structured & Constrained Generation (`11/05`)](../../../../learning/11-llm-internals-and-generation/05_structured_and_constrained_generation.ipynb) · [Structured Outputs & Function Calling (`12/02`)](../../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb)

## Architecture & Structured Output Selection

```mermaid
flowchart TB
    Input["Retail Catalog or Reviews Table"] --> Choice{"Need Multi-Field Schema or Single Primitive?"}
    Choice -->|"Multi-field STRUCT in SELECT"| Gen["AI.GENERATE with output_schema"]
    Choice -->|"Single BOOL, INT64, FLOAT64"| Typed["AI.GENERATE_BOOL, _INT, _DOUBLE"]
    Choice -->|"Flat relational columns via MODEL"| Tvf["AI.GENERATE_TABLE or AI.GENERATE_TEXT"]
    Gen --> Check["Inspect status == empty string and dead-letter retries"]
    Typed --> Check
    Tvf --> Check
    Check --> Out["Typed BigQuery Merchandising Table"]
```

### Choosing the Right Text Generation Function

| Function | SQL Clause | Requires `CREATE MODEL`? | Output Shape | Best Retail Use Case |
| :--- | :---: | :---: | :--- | :--- |
| **`AI.GENERATE`** | `SELECT` (scalar) | No (omit `connection_id` or pass explicit connection) | Typed `STRUCT` matching `output_schema` + `full_response` + `status` (or `.result STRING` if no schema) | Multi-attribute SKU extraction, review summarization, optional Google Search grounding |
| **`AI.GENERATE_BOOL`** | `SELECT` (scalar) | No | `STRUCT<result BOOL, full_response JSON, status STRING>` | Strict boolean compliance flags (`has_eco_claim`, `contains_defect`) |
| **`AI.GENERATE_INT`** | `SELECT` (scalar) | No | `STRUCT<result INT64, full_response JSON, status STRING>` | Discrete integer priority buckets (`1` to `5`) |
| **`AI.GENERATE_DOUBLE`** | `SELECT` (scalar) | No | `STRUCT<result FLOAT64, full_response JSON, status STRING>` | Continuous scores or estimated discount elasticity |
| **`AI.GENERATE_TABLE`** | `FROM` (TVF) | Yes (`MODEL ... REMOTE`) | Flat top-level columns matching `output_schema` + pass-through inputs + `status` | Governed batch catalog enrichment feeding BI dashboards directly |
| **`AI.GENERATE_TEXT`** | `FROM` (TVF) | Yes (`MODEL ... REMOTE`) | Top-level `result STRING`, `full_response JSON`, `status STRING` + pass-through inputs | Free-form marketing copy over governed or tuned remote models |

### Crucial Field-Access Rule for `AI.GENERATE`

- **Without `output_schema`:** `AI.GENERATE('prompt', endpoint => 'gemini-3.8-flash')` returns `STRUCT<result STRING, full_response JSON, status STRING>` — read `.result`.
- **With `output_schema => 'material STRING, season STRING, has_eco_claim BOOL'`:** BigQuery replaces `.result` with your declared fields directly on the returned `STRUCT` (`enriched.material`, `enriched.season`, `enriched.has_eco_claim`, `enriched.status`). Accessing `enriched.result` when `output_schema` is set causes a field-not-found compilation error.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Accessing `.result` with `output_schema`** | `AI.GENERATE(..., output_schema => 'tag STRING').result` | Fails SQL analysis (`Field name result does not exist`). Access declared field names (`enriched.tag`) and `enriched.status` instead. |
| **Missing `prompt` Alias in TVFs** | Passing `(SELECT rich_description FROM ...)` into `AI.GENERATE_TABLE` | `AI.GENERATE_TABLE` and `AI.GENERATE_TEXT` require a `STRING` column named `prompt` in the input subquery. Alias `CONCAT(...) AS prompt`. |
| **Unbounded Completion Tokens** | Omitting `max_output_tokens` on batch `AI.GENERATE` | Always set `model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 160}}'` to bound output spend and latency. |
| **Passing `max_error_ratio` to `AI.GENERATE`** | `AI.GENERATE(..., max_error_ratio => 0.05)` | Fails SQL analysis (`Named argument max_error_ratio not found`). `max_error_ratio` belongs strictly to managed operators (`AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`); on `AI.GENERATE`, project `enriched.status` and count `COUNTIF(enriched.status != '')` to route failed rows to a retry queue. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook executing `AI.GENERATE` structured extraction, typed scalars, `AI.GENERATE_TABLE`, and a Break-It schema diagnostic |
| [`demo.sql`](./demo.sql) | End-to-end SQL demo (`demo_gemini_table_model` + structured `AI.GENERATE` + typed scalars + `AI.GENERATE_TABLE` + `AI.GENERATE_TEXT`) |
| [`demo.py`](./demo.py) | Cloud-native runner supporting `--print-plan`, `--sql-dry-run`, and live guarded execution |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge extracting structured product-defect telemetry from `retail_multilingual_reviews` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until structured schema extraction is implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution using `solution_` prefixed model names |
| [`solution.py`](./solution.py) | Complete Python reference solution with typed output assertions |

```bash
# 1. Offline rendered SQL and guardrail check
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.2_ai_generate_and_structured_outputs/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Constrained Multi-Field Extraction (`Statement 1`):** Calls `AI.GENERATE` with `output_schema => 'primary_material STRING, target_season STRING, has_eco_claim BOOL, quality_tier STRING'` and `model_params` capping `temperature: 0.1` and `max_output_tokens: 160`. Downstream `SELECT` reads `enriched.primary_material`, `enriched.target_season`, `enriched.has_eco_claim`, `enriched.quality_tier`, and `enriched.status` directly—never `.result`.
2. **Typed Scalar Primitives (`Statement 2`):** Demonstrates `AI.GENERATE_BOOL`, `AI.GENERATE_INT`, and `AI.GENERATE_DOUBLE` side by side on `retail_multilingual_reviews`, emitting strongly typed `BOOL`, `INT64`, and `FLOAT64` attributes ready for `WHERE` filters and numeric aggregations without `SAFE_CAST`.
3. **Governed Remote Model Registration (`Statement 3`):** Registers `demo_gemini_table_model` over `gemini-3.8-flash` using `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}` so table-valued calls (`AI.GENERATE_TABLE` and `AI.GENERATE_TEXT`) execute under explicit connection IAM.
4. **Flat Relational Batch Enrichment (`Statements 4–5`):** Runs `AI.GENERATE_TABLE` (producing flat top-level columns alongside pass-through `product_id`, `brand`, and `retail_price`) and `AI.GENERATE_TEXT` with `max_output_tokens` bounds and `status` checks.
5. **Optional Grounding & Retry Discipline:** When external retail product verification is required, pass Google Search grounding flags via `model_params`; always inspect `COUNTIF(status != '')` and route failed rows to a dead-letter retry queue (reserving `max_error_ratio` for managed operators `AI.IF`/`AI.CLASSIFY`/`AI.SCORE`/`AI.AGG` in Lesson `01.3`).

### Production Design & Schema Evolution Notes

- **Versioned Output Tables Over Ad-Hoc Views:** Materialize structured `AI.GENERATE` or `AI.GENERATE_TABLE` results into partitioned BigQuery tables (`PARTITION BY DATE(enriched_at)`) rather than running generative queries inside BI views, so dashboards never trigger repeated Gemini billing on every refresh.
- **Dead-Letter Replay Pattern:** Split outputs cleanly using `WHERE status = ''` for downstream production marts and `WHERE status != ''` for an operational dead-letter table (`retry_count`, `status`, `prompt_hash`) so transient `429` or safety-filter responses are replayed deterministically without re-billing succeeded rows.
- **Schema Compatibility Across Model Upgrades:** Keep `output_schema` field types narrow (`STRING`, `BOOL`, `INT64`, `FLOAT64`, `ARRAY<STRING>`) and pair every field name with explicit domain wording in the prompt (`return_risk_score: integer 1 to 5`) so switching from `gemini-3.8-flash` to `gemini-3.5-flash-lite` preserves identical column contracts.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, confirm every contract below:

- [ ] Declares a multi-field `output_schema` (`defect_category STRING, severity_level INT64, requires_replacement BOOL, concise_reason STRING`) and reads fields directly from the returned `STRUCT` without referencing `.result`.
- [ ] Sets `temperature <= 0.2` and `max_output_tokens <= 200` inside `model_params` to guarantee deterministic, cost-bounded JSON decoding.
- [ ] Projects `status` on every row and filters or counts rows with `status != ''` so silent `NULL` outputs never leak into downstream aggregates.
- [ ] Uses `solution_` prefixes on any created remote model (`solution_gemini_defect_model`) and passes `--print-plan` and `--sql-dry-run`.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Choosing GenAI Functions | [Choose a Text Generation Function](https://docs.cloud.google.com/bigquery/docs/choose-text-generation-function) |
| Choosing ML Text Functions | [Choose a BigQuery ML Text Function](https://docs.cloud.google.com/bigquery/docs/choose-ml-text-function) |
| Gemini Text Tutorial | [Generate Text Using Gemini in BigQuery](https://docs.cloud.google.com/bigquery/docs/generate-text-tutorial-gemini) |
| Structured Table Generation | [Generate Structured Tables with `AI.GENERATE_TABLE`](https://docs.cloud.google.com/bigquery/docs/generate-table) |
| `AI.GENERATE` Syntax | [`AI.GENERATE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate) |
| `AI.GENERATE_BOOL` Syntax | [`AI.GENERATE_BOOL` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-bool) |
| `AI.GENERATE_INT` Syntax | [`AI.GENERATE_INT` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-int) |
| `AI.GENERATE_DOUBLE` Syntax | [`AI.GENERATE_DOUBLE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-double) |
| `AI.GENERATE_TEXT` Syntax | [`AI.GENERATE_TEXT` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-text) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
