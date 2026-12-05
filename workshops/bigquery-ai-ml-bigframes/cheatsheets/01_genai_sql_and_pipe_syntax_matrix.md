# Cheatsheet 01: Managed Generative AI SQL, Model Routing & Pipe Syntax Matrix

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 01](../architectures/01_genai_sql_and_model_routing_adr.md) | [References](../references/README.md)

## 1. Managed GenAI SQL Operator Selection Matrix

Choose the narrowest managed SQL operator that fits the analytical task. Managed operators (`AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.TRANSLATE`) avoid manual prompt boilerplate and allow BigQuery to apply cost and batching optimizations automatically.

| Function | Launch Stage | Return Type & SQL Clause | Mandatory Syntax Rule | Primary Use Case |
| :--- | :---: | :--- | :--- | :--- |
| **`AI.GENERATE`** | GA | Scalar `STRUCT` (`result`, `full_response`, `status`, or typed fields via `output_schema`) in `SELECT` | Pass `endpoint => 'gemini-3.8-flash'` (optional), `output_schema => '...'`, `max_error_ratio => 0.05`. **Omit `connection_id`** to use end-user credentials or pass an explicit Cloud resource connection; **never** pass `connection_id => 'DEFAULT'`. | Typed multi-field JSON/STRUCT extraction, multimodal reasoning over `ObjectRef`, and Google Search grounding (`model_params`). |
| **`AI.GENERATE_BOOL` / `_INT` / `_DOUBLE`** | GA | Scalar `STRUCT<result BOOL\|INT64\|FLOAT64, ...>` in `SELECT` | Single prompt expression (or tuple `(instr, col)` for multimodal/multi-part inputs) plus optional `endpoint` and `connection_id`. | Direct scalar extraction when a downstream predicate, join key, or KPI expects a strict SQL primitive. |
| **`AI.GENERATE_TEXT`** | GA | Table-Valued Function (`FROM`) | Requires a pre-created `MODEL` (`REMOTE WITH CONNECTION`) and returns `ml_generate_text_llm_result` / `ml_generate_text_status`. | Batch text generation, tuned Gemini endpoints, partner/open models (`Claude`, `Llama`), or legacy pipelines requiring an explicit `MODEL` artifact. |
| **`AI.GENERATE_TABLE`** | GA | Table-Valued Function (`FROM`) | Requires `MODEL` + `STRUCT('...' AS output_schema, ...)` and flattens structured LLM outputs directly into typed SQL columns. | Schema-enforced bulk enrichment where each row expands into relational columns without manual `JSON_VALUE` unpacking. |
| **`AI.IF`** | GA | Scalar `BOOL` in `WHERE` / `JOIN` / `SELECT` | **Single-STRUCT rule:** Always wrap multi-part prompt + column inside one tuple: `AI.IF(('Is this a sizing complaint? ', review_text))`. Never call 2-arg `AI.IF('prompt', col)`. | Semantic filtering (`WHERE AI.IF(...)`) and semantic joins (`JOIN ... ON AI.IF(...)`); supports `optimization_mode => 'MINIMIZE_COST'`. |
| **`AI.CLASSIFY`** | GA | Scalar `STRING` in `SELECT` / `GROUP BY` | Pass `(input_expr, categories => ['A', 'B', ...])` or labeled category structs; supports `optimization_mode => 'MINIMIZE_COST'`. | Zero-shot taxonomy routing, ticket triage, and semantic `GROUP BY AI.CLASSIFY(...)` rollups. |
| **`AI.SCORE`** | GA | Scalar `FLOAT64` in `SELECT` / `ORDER BY` | **Single-STRUCT rule:** Always wrap rubric + column inside one tuple: `AI.SCORE(('Score urgency 1 to 10: ', review_text))`. Never call 2-arg `AI.SCORE('rubric', col)`. | Rubric-driven prioritization (`ORDER BY AI.SCORE(...) DESC LIMIT 20`). |
| **`AI.AGG`** | GA | Aggregate `STRING` in `SELECT ... GROUP BY` | Keep group cardinality `<= 1,000` groups and watch the `10,000`-token aggregate output cap; supply concise summarization instructions. | Cross-row theme synthesis per product category, region, or account cohort. |
| **`AI.TRANSLATE`** | GA | Scalar `STRING` in `SELECT` | Pass text expression and `target_language => 'es'` (uses end-user credentials with zero Cloud resource connection required). | Fast multilingual normalization of reviews, support tickets, or product catalogs inline in SQL. |
| **`AI.COUNT_TOKENS`** | GA | Scalar `STRUCT<total_tokens INT64, status STRING>` in `SELECT` | Run as a pre-flight `SUM(AI.COUNT_TOKENS(...).total_tokens)` query before launching large `AI.GENERATE` batches. | Deterministic token-budget estimation and FinOps gating prior to full-table inference. |

## 2. Canonical Model Routing & Location Matrix

Route generative workloads by complexity, latency, and modality using only active canonical Gemini 3 / 4 model IDs.

```mermaid
flowchart LR
    Q["Incoming BigQuery AI Workload"] --> D1{"Requires Real-Time Audio or Voice?"}
    D1 -->|"Yes"| Live["gemini-3.8-live · Regional us-central1"]
    D1 -->|"No"| D2{"High-Volume Triage or Distillation?"}
    D2 -->|"Yes"| Lite["gemini-3.5-flash-lite · Global Endpoint"]
    D2 -->|"No"| D3{"Complex Multi-Doc Reasoning or Audit?"}
    D3 -->|"Yes"| Pro["gemini-4-argon · Global Endpoint"]
    D3 -->|"No"| Flash["gemini-3.8-flash · Global Default"]
```

| Model ID | Routing Location | Role in Workshop | Typical SQL / SDK Entrypoint |
| :--- | :---: | :--- | :--- |
| **`gemini-3.8-flash`** | `global` | Balanced default for `AI.GENERATE`, multimodal extraction, and agent synthesis | `endpoint => 'gemini-3.8-flash'` / `BqAiConfig.gemini_model` |
| **`gemini-3.5-flash-lite`** | `global` | High-throughput classification, triage, and low-cost batch extraction | `endpoint => 'gemini-3.5-flash-lite'` / `BqAiConfig.gemini_lite_model` |
| **`gemini-4-argon`** | `global` | Deep reasoning, complex policy/financial analysis, and LLM-as-judge auditing | `endpoint => 'gemini-4-argon'` / `BqAiConfig.gemini_pro_model` |
| **`gemini-3.8-live`** | `us-central1` | Regional bidirectional audio / voice streaming (`Live API` only) | `BqAiConfig.gemini_live_model` (`resolve_model_location`) |

## 3. Connection & Remote Model Guardrails

| Pattern | Correct Syntax | Forbidden Anti-Pattern & Why It Fails |
| :--- | :--- | :--- |
| **Default End-User Credentials (`AI.*`)** | `AI.GENERATE(('Summarize: ', body), endpoint => 'gemini-3.8-flash')` | `connection_id => 'DEFAULT'` — rejected by BigQuery SQL validator and `bq_ai_lab.sql_guard`; omit `connection_id` instead or pass an explicit connection ID. |
| **Explicit Cloud Resource Connection** | `connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'` | Hardcoding personal project IDs or creating static service-account JSON keys. |
| **Remote Model DDL** | `CREATE OR REPLACE MODEL \`${PROJECT_ID}.${BQ_DATASET}.demo_gemini_remote\` REMOTE WITH CONNECTION \`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}\` OPTIONS (endpoint = 'gemini-3.8-flash');` | Referencing retired Gemini series IDs (blocked by `tools/check_retired_models.py` and `tools/bq_dry_run.py`). |
| **`MINIMIZE_COST` Distillation** | `AI.CLASSIFY(body, ['billing', 'shipping'], optimization_mode => 'MINIMIZE_COST', embeddings => body_embedding)` | Setting `optimization_mode => 'MINIMIZE_COST'` on `AI.GENERATE` or without precomputed `embeddings =>` when distillation requires vector clustering. |

## 4. Copy-Pasteable SQL Patterns

### 4.1 Single-STRUCT `AI.IF`, `AI.CLASSIFY`, `AI.SCORE` + `AI.GENERATE` Schema Extraction

```sql
SELECT
  review_id,
  AI.CLASSIFY(
    review_text,
    ['sizing', 'shipping', 'quality', 'billing']
  ) AS issue_category,
  AI.SCORE(
    ('Rate refund urgency from 1.0 (low) to 10.0 (critical): ', review_text)
  ) AS urgency_score,
  AI.GENERATE(
    ('Extract concise summary and recommended action: ', review_text),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'summary STRING, action STRING, needs_escalation BOOL',
    max_error_ratio => 0.05
  ) AS triage_struct
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
WHERE AI.IF(('Does this review mention a damaged or missing item? ', review_text))
ORDER BY urgency_score DESC
LIMIT 20;
```

### 4.2 Pre-Flight Token Audit (`AI.COUNT_TOKENS`) & Inline Translation (`AI.TRANSLATE`)

```sql
SELECT
  COUNT(*) AS candidate_rows,
  SUM(
    AI.COUNT_TOKENS(
      ('Classify and summarize: ', review_text),
      endpoint => 'gemini-3.8-flash'
    ).total_tokens
  ) AS estimated_prompt_tokens
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
LIMIT 100;

SELECT
  review_id,
  language_code,
  AI.TRANSLATE(review_text, target_language => 'en') AS english_review
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
WHERE language_code != 'en'
LIMIT 25;
```

## 5. GoogleSQL Pipe Syntax (`|>`) Quick Reference

GoogleSQL pipe syntax replaces deeply nested subqueries with linear left-to-right dataflows. Each `|>` operator consumes only the schema emitted by the immediately preceding stage.

| Pipe Operator | Standard SQL Equivalent | Key Rule |
| :--- | :--- | :--- |
| **`FROM table`** | Starting relation | A pipe query can begin directly with `FROM` — no leading `SELECT` required. |
| **`\|> EXTEND expr AS col`** | `SELECT *, expr AS col` | Appends computed columns (including `AI.CLASSIFY` / `AI.SCORE` / `AI.TRANSLATE`) without dropping existing columns. |
| **`\|> WHERE predicate`** | `WHERE`, `HAVING`, `QUALIFY` | Works at any stage — replaces `HAVING` after `AGGREGATE` and `QUALIFY` after window functions. |
| **`\|> AGGREGATE agg GROUP BY col`** | `SELECT col, agg ... GROUP BY col` | `GROUP BY` lives inside `AGGREGATE`; there is no standalone `\|> GROUP BY`. |
| **`\|> SELECT cols`** | Final projection / `WINDOW` | Emits an exact column schema; disallows aggregate functions (use `\|> AGGREGATE`). |
| **`\|> SET` / `\|> DROP` / `\|> RENAME`** | In-place column edits | Updates values, prunes intermediate fields, or renames aliases cleanly. |
| **`\|> CALL tvf(...)`** | `FROM tvf((subquery), ...)` | Passes the current piped table directly as the first table argument to a TVF. |

### Pipe Syntax FinOps Example

```sql
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
|> WHERE review_text IS NOT NULL
|> EXTEND AI.TRANSLATE(review_text, target_language => 'en') AS en_text
|> EXTEND AI.CLASSIFY(en_text, ['sizing', 'shipping', 'quality', 'billing']) AS topic
|> AGGREGATE COUNT(*) AS review_count, AI.AGG(en_text, 'Summarize top complaint in 1 sentence') AS theme
   GROUP BY topic
|> WHERE review_count >= 3
|> ORDER BY review_count DESC;
```

## 6. Official Documentation References

- [Generative AI Overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview)
- [Choose a Text Generation Function](https://docs.cloud.google.com/bigquery/docs/choose-text-generation-function)
- [`AI.GENERATE` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate)
- [`AI.IF` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-if)
- [`AI.CLASSIFY` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify)
- [`AI.SCORE` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-score)
- [`AI.AGG` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-agg)
- [`AI.TRANSLATE` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-translate)
- [`AI.COUNT_TOKENS` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-count-tokens)
- [Pipe Syntax Guide](https://docs.cloud.google.com/bigquery/docs/pipe-syntax-guide)
- [Pipe Syntax Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/pipe-syntax)
