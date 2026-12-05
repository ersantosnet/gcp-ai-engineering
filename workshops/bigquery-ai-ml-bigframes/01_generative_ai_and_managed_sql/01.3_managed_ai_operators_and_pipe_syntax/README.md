# Lesson 01.3 — Managed AI Operators (`AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.TRANSLATE`) & Pipe Syntax (`|>`)

**Module:** [Module 01 — Generative AI & Managed SQL](../README.md)
**Industry Vertical:** Retail & Global E-Commerce (`bq_ai_workshop.retail_multilingual_reviews`, `bq_ai_workshop.support_tickets`)
**Runtime Contract:** BigQuery (`US`), GA Managed AI SQL Operators + GoogleSQL Pipe Syntax (`|>`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 01](../../lectures/01_generative_ai_and_managed_sql.md) · [ADR 01](../../architectures/01_genai_sql_and_model_routing_adr.md) · [Cheatsheet 01](../../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

When retail analytics teams triage multilingual reviews across Spanish, Portuguese, French, German, and English storefronts, hand-crafting JSON prompts inside nested CTEs becomes noisy and error-prone. Every team reinvents boolean classification prompts, ordinal scoring scales, and cross-row theme summarization slightly differently—leading to inconsistent KPIs across merchandising, logistics, and customer support.

BigQuery addresses this with **GA managed analytical AI operators** paired with **GoogleSQL pipe syntax (`|>`)**:

1. **`AI.TRANSLATE` (GA):** Normalizes multilingual reviews inline using end-user credentials with zero Cloud Resource Connection setup (`nmt` default for fast neural translation, or `translation-llm` for idiomatic nuance).
2. **`AI.IF((...))` & `AI.SCORE((...))` (GA):** Embed semantic predicates directly inside `WHERE` / `JOIN` clauses and rubric-driven ranking inside `ORDER BY`, enforcing the single-`STRUCT` multi-part tuple contract `((...))`.
3. **`AI.CLASSIFY` & `AI.AGG` (GA):** Map unstructured rows onto governed taxonomies (with optional `(category, description)` definitions) and reduce groups into concise natural-language executive briefs.
4. **GoogleSQL Pipe Syntax (`|>`):** Eliminates deeply nested CTEs by expressing `FROM -> WHERE -> EXTEND -> AGGREGATE -> ORDER BY -> LIMIT` linearly from top to bottom.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Translate multilingual customer reviews inline with `AI.TRANSLATE` (GA) and explain how its end-user credential model differs from remote `ML.TRANSLATE` (`CLOUD_AI_TRANSLATE_V3`) in Module `02.4`.
2. Write valid single-`STRUCT` prompts for `AI.IF((...))` and `AI.SCORE((...))` to filter and rank retail feedback without triggering two-argument compilation failures.
3. Classify text into structured categories with `AI.CLASSIFY` (both plain string lists and `ARRAY<STRUCT<category, description>>`) and synthesize group-level briefs with `AI.AGG` while honoring group (`<= 1,000`) and output-token (`10,000`) limits.
4. Compose multi-stage AI enrichment pipelines cleanly using GoogleSQL pipe operators (`|> WHERE`, `|> EXTEND`, `|> AGGREGATE ... GROUP BY`, `|> ORDER BY`, `|> LIMIT`).

## 🧠 Intuition First

### Map-Reduce Semantic Aggregation (`AI.AGG`) & Group Cardinality Scaling

- **What it does:** `AI.AGG` partitions rows by your `GROUP BY` key, summarizes chunks hierarchically within each group, and returns a single `STRING` brief per group capped at `10,000` output tokens.
- **Why you care:** Grouping `AI.AGG` by a high-cardinality key like `order_id` or `user_id` (50,000 groups) launches 50,000 independent LLM synthesis calls, spiking latency and quota pressure. Grouping by coarse operational buckets (`category` or `complaint_topic`, e.g., `4–20` groups) keeps execution fast and well below BigQuery's `<= 1,000` recommended group ceiling and `<= 20M` row guidance.
- **Knob to turn:** Filter rows with `|> WHERE` *before* `|> AGGREGATE`, group by low-cardinality dimensions (`<= 1,000` groups), keep your synthesis instruction concise, and enforce an explicit `LIMIT`.
- **Formula:**

$$T_{\text{agg-out}} \le \min\left(G \cdot \bar{t}_{\text{brief}}, \quad G \cdot 10{,}000\right), \qquad G \le 1{,}000 \text{ recommended}$$

- **Python intuition:**

```python
import numpy as np

# Compare grouping by 4 retail categories vs 5,000 SKUs (avg 80 output tokens/brief)
groups = np.array([4, 50, 1_000, 5_000])
out_tokens = groups * 80
within_recommended_cap = groups <= 1_000  # [True, True, True, False]
```

- **Worked example:** Suppose a merchandising analyst summarizes `60,000` translated reviews across `4` retail categories (`Outerwear`, `Footwear`, `Electronics`, `Home`) with a 2-sentence brief (~`80` tokens each). Total output across all four groups is `320` tokens—tiny compared to the `10,000`-token per-group ceiling—and executes in 4 parallel reduction trees instead of thousands.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Distributed Aggregation & Parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Prompt Anatomy & Patterns (`12/01`)](../../../../learning/12-prompt-and-context-engineering/01_prompt_anatomy_and_patterns.ipynb)

## Architecture & Linear Pipe Composition

```mermaid
flowchart LR
    Src["FROM retail_multilingual_reviews"] --> S1["Pipe WHERE created_at filter"]
    S1 --> S2["Pipe EXTEND AI.TRANSLATE GA to English"]
    S2 --> S3["Pipe EXTEND AI.CLASSIFY taxonomy topic"]
    S3 --> S4["Pipe EXTEND AI.SCORE single-STRUCT urgency"]
    S4 --> S5["Pipe WHERE AI.IF single-STRUCT defect check"]
    S5 --> S6["Pipe AGGREGATE AI.AGG GROUP BY topic"]
    S6 --> S7["Pipe ORDER BY and LIMIT <= 1000"]
```

### Managed SQL Operators Quick Matrix (All Verified GA)

| Operator | Clause | Credential / Connection Model | Key Contract & Operational Bound |
| :--- | :---: | :--- | :--- |
| **`AI.TRANSLATE`** | `SELECT` / `\|> EXTEND` | End-user credentials (no `connection_id` needed) | `target_language => 'en'`; default `nmt` engine vs. `translation-llm` for idiomatic copy. Contrast with remote `ML.TRANSLATE` (`CLOUD_AI_TRANSLATE_V3`) in Lesson `02.4`. |
| **`AI.IF`** | `WHERE` / `JOIN` / `SELECT` | Omit `connection_id` (default) or explicit connection | Returns `BOOL`. Multi-part prompts MUST use single-STRUCT syntax: `AI.IF(('Is this a defect?', review_en))`. |
| **`AI.CLASSIFY`** | `SELECT` / `GROUP BY` / `\|> EXTEND` | Omit `connection_id` (default) or explicit connection | Accepts `categories => ['A', 'B']` or `ARRAY<STRUCT<category STRING, description STRING>>`; supports `output_mode => 'single'` or `'multi'`. |
| **`AI.SCORE`** | `SELECT` / `ORDER BY` / `\|> EXTEND` | Omit `connection_id` (default) or explicit connection | Returns `FLOAT64`. Multi-part prompts MUST use single-STRUCT syntax: `AI.SCORE(('Rate urgency 1 to 10:', review_en))`. |
| **`AI.AGG`** | `SELECT ... GROUP BY` / `\|> AGGREGATE` | Omit `connection_id` (default) or explicit connection | Up to `20M` rows recommended; keep groups `<= 1,000`; `10,000`-token output ceiling per group. |

### Why GoogleSQL Pipe Syntax (`|>`) Fits AI Pipelines

Traditional SQL forces readers to jump inside-out across four nested subqueries whenever a column produced by `AI.TRANSLATE` feeds `AI.CLASSIFY`, which in turn feeds `AI.IF` and `AI.AGG`. With pipe syntax:

- Queries begin directly with `FROM table` (no outer `SELECT` wrapper needed).
- `|> EXTEND expr AS col` appends an AI-computed column while keeping every upstream column visible to the next stage.
- `|> WHERE` works uniformly before *and* after `|> AGGREGATE` (replacing both `HAVING` and `QUALIFY`).
- `GROUP BY` lives directly inside `|> AGGREGATE ... GROUP BY ...` so aggregations remain visually atomic.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Two-Argument `AI.IF` / `AI.SCORE`** | `AI.IF('Is this urgent?', review_text)` | Blocked by `bq_ai_lab.sql_guard` (`AI_IF_SCORE_SINGLE_STRUCT`) and `tools/bq_dry_run.py`. Always wrap prompt parts inside one tuple: `AI.IF(('Is this urgent?', review_text))`. |
| **Unbounded `AI.AGG` Cardinality** | `SELECT user_id, AI.AGG(review_text, '...') GROUP BY user_id` (no `LIMIT`) | `bq_ai_lab.sql_guard` flags `AI_AGG_BUDGET_WARNING`. Group by coarse dimensions (`<= 1,000` groups) and attach an explicit `LIMIT`. |
| **Wrong Parameter Name on `AI.TRANSLATE`** | Passing `connection_id => 'DEFAULT'` or assuming remote-model syntax | `AI.TRANSLATE` takes `target_language => 'en'` and uses end-user credentials with no connection argument. |
| **Using `\|> GROUP BY` Standalone** | Writing `\|> GROUP BY category` as its own pipe step | GoogleSQL pipe syntax places `GROUP BY` inside `\|> AGGREGATE ... GROUP BY category`. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook executing inline `AI.TRANSLATE`, single-STRUCT `AI.IF`/`AI.SCORE`, `AI.CLASSIFY`, `AI.AGG` in a pipe chain, plus Break-It checks |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL demo combining GA managed operators and `\|>` pipe syntax on `retail_multilingual_reviews` |
| [`demo.py`](./demo.py) | Live-first Python CLI supporting `--print-plan`, `--sql-dry-run`, and guarded execution |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge building a pipe-syntax triage pipeline over `support_tickets` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the managed-operator pipe query is implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution combining `AI.CLASSIFY`, `AI.SCORE((...))`, `AI.IF((...))`, and `AI.AGG` with `\|>` |
| [`solution.py`](./solution.py) | Complete Python reference solution with live execution assertions |

```bash
# 1. Offline rendered SQL and guardrail check
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.3_managed_ai_operators_and_pipe_syntax/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run byte estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.3_managed_ai_operators_and_pipe_syntax/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.3_managed_ai_operators_and_pipe_syntax/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Inline GA Translation (`Statement 1`):** Streams `retail_multilingual_reviews` through `|> EXTEND AI.TRANSLATE(review_text, target_language => 'en') AS review_en`, normalizing Spanish, Portuguese, French, and German feedback without provisioning a remote translation model or Cloud Resource Connection.
2. **Single-STRUCT Filtering & Rubric Scoring (`Statement 2`):** Applies `|> WHERE AI.IF(('Does this retail review report a product defect, sizing mismatch, or delivery failure?', review_en))` and `|> EXTEND AI.SCORE(('Rate customer churn urgency from 1 (low) to 10 (critical):', review_en)) AS urgency_score`. Wrapping multi-part inputs inside a single tuple `((...))` satisfies the verified BigQuery GA signature and passes `bq_ai_lab.sql_guard`.
3. **Taxonomy Classification with Descriptions (`Statement 3`):** Maps translated reviews onto explicit `(category, description)` definitions via `AI.CLASSIFY`, giving the model crisp domain boundaries between `Sizing & Fit`, `Shipping & Delivery`, `Product Quality`, and `Billing & Refund`.
4. **Bounded Semantic Aggregation (`Statement 4`):** Chains `|> AGGREGATE COUNT(*) AS review_count, ROUND(AVG(urgency_score), 2) AS avg_urgency, AI.AGG(review_en, 'Summarize recurring customer issues and top recommended operational fix in 2 sentences.') AS executive_brief GROUP BY complaint_topic |> ORDER BY review_count DESC |> LIMIT 20`, respecting both the `<= 1,000` group cap and `10,000`-token per-group output ceiling.
5. **Live Runner & Assertions (`demo.py`):** Runs `validate_sql_guardrails` before touching BigQuery, prints dry-run byte projections with `--sql-dry-run`, and formats concise executive tables without overflowing terminal output.

### Production Design & Pipe-Pipeline Notes

- **Filter Cheap Predicates Before AI Operators:** Always place deterministic relational filters (`|> WHERE created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY) AND star_rating <= 3`) ahead of `AI.TRANSLATE`, `AI.CLASSIFY`, and `AI.IF` so LLM inference executes only on actionable rows.
- **English Normalization Before Cross-Locale Aggregation:** Run `AI.TRANSLATE(review_text, target_language => 'en')` *before* `AI.CLASSIFY` and `AI.AGG` when analyzing global storefronts so multilingual complaint clusters align to one canonical taxonomy and executive summary language.
- **Deterministic Tie-Breaking After `AI.SCORE`:** Because semantic scores can tie on similar tickets, always include a deterministic secondary sort key (`|> ORDER BY urgency_score DESC, arr_usd DESC, ticket_id ASC`) to keep operational escalation queues reproducible across reruns.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, verify every requirement:

- [ ] Starts the pipeline with `FROM \`${PROJECT_ID}.${BQ_DATASET}.support_tickets\`` and chains GoogleSQL pipe operators (`|>`) linearly without nested subqueries.
- [ ] Wraps every multi-part `AI.IF((...))` and `AI.SCORE((...))` prompt inside a single parenthesized `STRUCT` tuple `((...))`.
- [ ] Places `GROUP BY` inside `|> AGGREGATE ... GROUP BY ...` (never a standalone `|> GROUP BY` step) and includes `|> LIMIT` (`<= 1,000`) to keep `AI.AGG` cardinality bounded.
- [ ] Passes `tools/bq_dry_run.py`, `--print-plan`, and `--sql-dry-run` with zero warnings.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| `AI.IF` Reference | [`AI.IF` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-if) |
| `AI.CLASSIFY` Reference | [`AI.CLASSIFY` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify) |
| `AI.SCORE` Reference | [`AI.SCORE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-score) |
| `AI.AGG` Reference | [`AI.AGG` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-agg) |
| `AI.TRANSLATE` Reference | [`AI.TRANSLATE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-translate) |
| Pipe Syntax User Guide | [Work with Pipe Query Syntax](https://docs.cloud.google.com/bigquery/docs/pipe-syntax-guide) |
| Pipe Syntax SQL Reference | [GoogleSQL Pipe Query Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/pipe-syntax) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
