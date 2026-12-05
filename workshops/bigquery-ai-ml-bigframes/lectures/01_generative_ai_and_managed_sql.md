# Lecture 01: Generative AI and Managed SQL Functions in BigQuery

**Module Alignment:** [`01_generative_ai_and_managed_sql`](../01_generative_ai_and_managed_sql/) (Lessons `01.1` through `01.4`)
**Industry Vertical:** Retail and Global E-Commerce (`thelook_ecommerce` and multilingual customer reviews)
**Runtime Contract:** Google Cloud BigQuery (`US`), Vertex AI `global` endpoints (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 01](../architectures/01_genai_sql_and_model_routing_adr.md) · [Cheatsheet 01](../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Engineering Problem

Global retail and e-commerce platforms maintain product catalogs, supplier metadata, return logs, and customer reviews across dozens of languages inside BigQuery. Moving unstructured text analysis outside the warehouse into ad-hoc Python microservices fails production teams in four concrete ways:

1. **Data Movement and Glue-Code Tax:** Exporting 500,000 review rows over network egress, batching asynchronous HTTP requests to Vertex AI, handling exponential backoff on `429 ResourceExhausted` errors, and staging JSON outputs back into BigQuery creates brittle ETL jobs that drift out of sync with upstream tables.
2. **Invalid Connection and Prompt Contracts:** Early prototypes frequently pass `connection_id => 'DEFAULT'` or two positional string arguments to `AI.IF` and `AI.SCORE`. Both fail BigQuery SQL compilation because default connections activate when `connection_id` is omitted, and multi-part prompts in `AI.IF` and `AI.SCORE` require a single `STRUCT` tuple `((...))`.
3. **Unchecked Token and Scan Multiplication:** Calling an LLM over an unpruned catalog without `AI.COUNT_TOKENS` pre-flight estimation or `maximum_bytes_billed` caps triggers two compounding bills: BigQuery's `10 MiB` per-table minimum scan floor and unbounded Vertex AI prompt and completion token volume.
4. **Over-Paying for High-Volume Binary and Categorical Tasks:** Routing 100,000 binary return-intent filters to a flagship reasoning model wastes latency and budget when `gemini-3.5-flash-lite` or BigQuery's embedded `optimization_mode => 'MINIMIZE_COST'` distillation over precomputed embeddings achieves comparable accuracy at a fraction of the token cost.

BigQuery solves these failure modes by embedding generative and managed AI operators directly inside GoogleSQL, composing them linearly through pipe syntax (`|>`), and coupling execution with `AI.COUNT_TOKENS` FinOps controls and Cloud Resource Connection IAM.

## Core Mental Model

Treat BigQuery AI SQL as a **declarative batch inference compiler**. Instead of manually managing worker pools, batch sizes, and retry queues in application code, you express row-level enrichment, boolean filtering, scoring, translation, and grouped summarization inside standard SQL expressions. BigQuery partitions the input table across distributed slots, batches requests to the selected Vertex AI endpoint or internal distilled classifier, handles transient retries up to `max_error_ratio`, and returns typed SQL columns (`BOOL`, `INT64`, `FLOAT64`, `STRING`, `STRUCT`, `ARRAY`) directly alongside relational attributes.

```mermaid
flowchart LR
    subgraph Input["Retail Tables in BigQuery"]
        T1["thelook_ecommerce.products"]
        T2["retail_multilingual_reviews"]
    end

    subgraph PreFlight["Pre-Flight Cost and Guardrail Plane"]
        G1["bq_ai_lab.sql_guard - Syntax and Policy Check"]
        G2["QueryJobConfig dry_run - Bytes Scanned and 10 MiB Floor"]
        G3["AI.COUNT_TOKENS - Projected Prompt Tokens"]
    end

    subgraph Operators["Managed SQL AI Operators in Pipe Chain"]
        OP1["AI.TRANSLATE GA - End-User Credentials"]
        OP2["AI.GENERATE with output_schema - Typed STRUCT"]
        OP3["AI.IF and AI.CLASSIFY - Optional MINIMIZE_COST with embeddings"]
        OP4["AI.SCORE and AI.AGG - <= 1000 Groups Recommended"]
    end

    subgraph Models["Canonical Model Endpoints"]
        M1["gemini-3.5-flash-lite - Fast High-Volume Triage"]
        M2["gemini-3.8-flash - Balanced Extraction and Summaries"]
        M3["gemini-4-argon - Multi-Constraint Reasoning"]
    end

    Input --> G1
    G1 --> G2
    G2 --> G3
    G3 --> OP1
    OP1 --> OP2
    OP2 --> OP3
    OP3 --> OP4
    OP2 --> M1
    OP2 --> M2
    OP3 --> M1
    OP4 --> M2
    OP4 --> M3
```

Three design boundaries govern every Module `01` query:

1. **Implicit Default Connection vs. Explicit Cloud Resource Connection:** Scalar `AI.*` functions work with an implicit default connection when you omit `connection_id` altogether (never write `connection_id => 'DEFAULT'`). Explicit Cloud Resource Connections (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`) remain mandatory for `CREATE MODEL ... REMOTE`, tuned adapters, partner or open models, HTTPS endpoints, and centralized service-account IAM governance (`roles/aiplatform.user`).
2. **Global vs. Regional Endpoint Routing:** Active text and multimodal Gemini models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`) and embeddings (`gemini-embedding-2`, `text-embedding-005`) route to `GOOGLE_CLOUD_LOCATION="global"` for highest availability, while live bidirectional streaming (`gemini-3.8-live`) routes to `us-central1` via `bq_ai_lab.config.resolve_model_location()`.
3. **End-User Credentials for `AI.TRANSLATE`:** Scalar `AI.TRANSLATE` (`GA`) executes under caller end-user credentials with no Cloud Resource Connection required (`nmt` default or `translation-llm`), unlike remote-model `ML.TRANSLATE` in Module `02`, which uses a connection service account granted `roles/cloudtranslate.user`.

## Intuition First

Three operational calculations govern query safety, token budgets, and distillation break-even thresholds across Module `01`.

### BigQuery Scan Floor vs. LLM Token Spend

- **What it does:** Separates BigQuery storage scan billing (`USD 6.25/TiB`, `10 MiB` minimum per referenced table) from Vertex AI token billing (`input_tokens * rate_in + output_tokens * rate_out`).
- **Why you care:** Joining five small lookup tables with a `10 MiB` `maximum_bytes_billed` limit fails immediately because five referenced tables bill a minimum of `50 MiB` (`52,428,800` bytes). Conversely, scanning 200,000 long product descriptions costs pennies in BigQuery scan fees while burning tens of dollars in LLM tokens unless bounded by `AI.COUNT_TOKENS`.
- **Knob to turn:** Enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default), filter rows with `WHERE` before calling `AI.*`, and project token spend via `AI.COUNT_TOKENS` on a sample before scaling.
- **Formula:**
  $$C_{\text{total}} = \frac{\max\left(B_{\text{scan}}, \quad 10\text{ MiB} \times T_{\text{ref}}\right)}{2^{40}} \cdot R_{\text{scan}} + \frac{N_{\text{in}} \cdot R_{\text{in}} + N_{\text{out}} \cdot R_{\text{out}}}{10^{6}}$$
- **Python intuition:**
  ```python
  billed_bytes = max(bytes_scanned, tables_referenced * 10 * 1024 * 1024)
  bq_scan_usd = (billed_bytes / (1024 ** 4)) * 6.25
  llm_usd = (prompt_tokens * rate_in_per_m + output_tokens * rate_out_per_m) / 1_000_000
  ```
- **Go deeper:** [Tokenization fundamentals (`07/01`)](../../../learning/07-tokenization/01_text_to_numbers_chars_words_bytes.ipynb) · [Tokens in production (`07/05`)](../../../learning/07-tokenization/05_tokens_in_production.ipynb) · [Caching, layout, and cost (`12/05`)](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb)

### Distillation Break-Even (`optimization_mode => 'MINIMIZE_COST'`)

- **What it does:** When `AI.IF` or `AI.CLASSIFY` receives precomputed `embeddings => ...` over a sufficiently large table (`~3,000+` rows), BigQuery labels a teacher subset with Gemini, trains an internal lightweight classifier on those embeddings, and predicts the remaining rows locally at near-zero marginal LLM cost.
- **Why you care:** Applying `MINIMIZE_COST` to a 50-row test query provides no savings because the teacher sample dominates, and applying it to `AI.GENERATE` or omitting `embeddings =>` fails validation because distillation is strictly exclusive to `AI.IF` and `AI.CLASSIFY` with supplied embeddings.
- **Knob to turn:** Provide precomputed `embeddings => review_embedding` on `AI.IF` or `AI.CLASSIFY` when row count $N \ge 3{,}000$; let `MINIMIZE_COST` default when embeddings are passed or declare it explicitly for clarity.
- **Formula:**
  $$\text{Savings Ratio} = 1 - \frac{N_{\text{teacher}} \cdot c_{\text{llm}} + (N - N_{\text{teacher}}) \cdot c_{\text{distill}}}{N \cdot c_{\text{llm}}}$$
- **Python intuition:**
  ```python
  n_rows, n_teacher, c_llm, c_distill = 100_000, 3_000, 0.0004, 0.00001
  direct_usd = n_rows * c_llm
  distilled_usd = n_teacher * c_llm + (n_rows - n_teacher) * c_distill
  savings_pct = 100.0 * (1.0 - distilled_usd / direct_usd)  # ~94.6% cost reduction
  ```
- **Go deeper:** [Encoders vs. LLMs (`10/06`)](../../../learning/10-nlp-foundations/06_encoders_vs_llms_for_ai_engineers.ipynb) · [Prompt optimization with evals (`12/03`)](../../../learning/12-prompt-and-context-engineering/03_prompt_optimization_with_evals.ipynb)

### Worked Example: Pre-Flight Token and Scan Budget for 50,000 Retail Reviews

Suppose a retail analyst enriches $N = 50{,}000$ customer reviews joined across $T_{\text{ref}} = 2$ tables (`retail_multilingual_reviews` and `v_ecommerce_products`). A dry run reports `bytes_scanned = 18_500_000` (`17.64 MiB`). Running `AI.COUNT_TOKENS` on a 500-row sample yields a mean of `180` input tokens per review (prompt instructions plus review text) and an expected `40` structured JSON output tokens per review.

| Cost Component | Calculation | Result |
| :--- | :--- | :---: |
| **BigQuery Billed Bytes Floor** | $\max(18.5\text{ MB}, 2 \times 10\text{ MiB}) = 20\text{ MiB} = 20{,}971{,}520\text{ bytes}$ | `20.0 MiB` (`USD 0.00012`) |
| **Total Input Tokens** | $50{,}000 \times 180$ | `9,000,000` tokens (`9.0M`) |
| **Total Output Tokens** | $50{,}000 \times 40$ | `2,000,000` tokens (`2.0M`) |
| **Distillation Eligible?** | $N = 50{,}000 \ge 3{,}000$ rows -> eligible for `MINIMIZE_COST` on `AI.IF`/`AI.CLASSIFY` with embeddings | Saves `> 90%` on triage columns |

```python
import numpy as np

sample_tokens = np.array([145, 210, 175, 190, 180])
mean_in = float(sample_tokens.mean())  # 180.0 tokens/row
projected_in = int(mean_in * 50_000)   # 9,000,000 input tokens
billed_floor = max(18_500_000, 2 * 10 * 1024 * 1024)  # 20,971,520 bytes
```

This single pre-flight calculation shows why BigQuery scan billing is negligible (`< 1 cent`) while prompt verbosity drives 99% of workload spend. Trimming 60 boilerplate prompt tokens cuts total LLM cost by one-third before the full query ever runs.

## BigQuery Engine Internals

### Managed Scalar and Table-Valued AI Functions (`GA`)

1. **`AI.GENERATE` and Typed Scalars (`AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`, `AI.GENERATE_TEXT`, `AI.GENERATE_TABLE`):**
   - `AI.GENERATE` accepts a string prompt, `ObjectRef`, or `STRUCT` combining text and multimodal references. Passing `output_schema => 'sentiment STRING, confidence FLOAT64, defect_tags ARRAY<STRING>'` forces constrained JSON decoding on Gemini and maps fields directly into a BigQuery `STRUCT`.
   - Always inspect `status` (empty string on success, diagnostic message on per-row failure) and configure `max_error_ratio` (for example, `0.05`) so isolated malformed rows do not abort a 100,000-row batch job.
   - Use `model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 256}}'` to enforce deterministic extraction and cap completion token variance.
2. **Managed Analytical Operators (`AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`):**
   - **`AI.IF((prompt, col))`** returns `BOOL` and can sit directly inside `WHERE` clauses. Multi-part prompts MUST be wrapped in a single `STRUCT` tuple `((...))`.
   - **`AI.SCORE((rubric, col))`** returns `FLOAT64` for continuous quality or urgency ranking, also requiring single-STRUCT multi-part syntax.
   - **`AI.CLASSIFY(input, categories => [...])`** supports `output_mode => 'single'` or `'multi'` and accepts either `ARRAY<STRING>` labels or `ARRAY<STRUCT<STRING, STRING>>` `(category, description)` pairs for higher zero-shot accuracy on subtle retail taxonomies.
   - **`AI.AGG(col, prompt => '...')`** performs map-reduce natural-language aggregation across rows in a `GROUP BY` group. Respect documented operational bounds: up to `20M` rows for text or single-image inputs, `<= 1,000` groups recommended to protect latency and quota, and a `10,000`-token output ceiling per group.
3. **`AI.TRANSLATE` (`GA`) vs. Remote `ML.TRANSLATE` (`GA`):**
   - `AI.TRANSLATE(text, target_language => 'en', model_type => 'nmt')` runs inline with no Cloud Resource Connection because it executes under end-user credentials. Set `model_type => 'translation-llm'` when idiomatic marketing nuance matters more than raw NMT speed.
   - Remote `ML.TRANSLATE` (covered in Module `02.4`) binds to a `CREATE MODEL ... REMOTE` `CLOUD_AI_TRANSLATE_V3` model using a Cloud Resource Connection granted `roles/cloudtranslate.user`, which fits batch service-account automation and glossary support.
4. **GoogleSQL Pipe Query Syntax (`|>`):**
   - Pipe queries start directly with `FROM` and chain self-contained relational operators (`|> WHERE`, `|> EXTEND`, `|> SET`, `|> DROP`, `|> RENAME`, `|> AGGREGATE ... GROUP BY`, `|> CALL`, `|> JOIN`, `|> LIMIT`).
   - Each operator sees only the output schema emitted by the previous stage. `|> WHERE` replaces both `HAVING` (after `AGGREGATE`) and `QUALIFY` (after window functions), eliminating deeply nested CTE pyramids in multi-stage AI enrichment queries.

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Dev as "Retail Data Engineer"
    participant Lab as "bq_ai_lab.sql_runner and pricing"
    participant BQ as "BigQuery US Slots"
    participant Vertex as "Vertex AI Global - gemini-3.8-flash"

    Dev->>Lab: "Render SQL template with ${PROJECT_ID}, ${BQ_DATASET}"
    Lab->>Lab: "validate_sql_guardrails() - no DEFAULT literal, single-STRUCT AI.IF"
    Lab->>BQ: "dry_run_query() -> bytes_scanned and schema_fields"
    BQ-->>Lab: "Estimate total_bytes_processed (0 USD billed)"
    Lab->>BQ: "SELECT AI.COUNT_TOKENS(...) on bounded sample"
    BQ-->>Lab: "Projected input tokens -> CostEstimate USD"
    Dev->>Lab: "execute_query_guarded(max_bytes_billed=104857600)"
    Lab->>BQ: "Run pipe query (|>) with AI.TRANSLATE, AI.CLASSIFY, AI.GENERATE, AI.AGG"
    BQ->>Vertex: "Parallel batched inference with max_error_ratio=0.05"
    Vertex-->>BQ: "Constrained JSON matching output_schema"
    BQ-->>Dev: "Typed retail insights table written to bq_ai_workshop"
```

## Annotated Code Walkthrough

The SQL query below implements the full Module `01` retail workflow—omitting `connection_id` for default-connection scalar calls, applying structured `output_schema`, chaining managed operators with pipe syntax `|>`, and keeping `AI.AGG` groups bounded by product category.

```sql
-- 1. Pre-flight token audit on a bounded slice before running full generation
SELECT
  COUNT(*) AS sample_rows,
  SUM(AI.COUNT_TOKENS(
    CONCAT('Extract structured attributes from product: ', rich_description),
    endpoint => 'gemini-3.8-flash'
  ).total_tokens) AS sample_input_tokens
FROM `my-project-id.bq_ai_workshop.v_ecommerce_products`
LIMIT 50;

-- 2. Structured catalog enrichment via AI.GENERATE + output_schema
SELECT
  product_id,
  brand,
  AI.GENERATE(
    CONCAT('Classify fabric, season, and sustainability claim for: ', rich_description),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'primary_material STRING, target_season STRING, has_eco_claim BOOL',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 128}}',
    max_error_ratio => 0.05
  ) AS enriched
FROM `my-project-id.bq_ai_workshop.v_ecommerce_products`
WHERE retail_price >= 25.0
LIMIT 20;

-- 3. Linear pipe-syntax review triage and grouped executive summarization
FROM `my-project-id.bq_ai_workshop.retail_multilingual_reviews`
|> WHERE review_date >= DATE '2026-10-01'
|> LIMIT 40
|> EXTEND AI.TRANSLATE(
     review_text,
     target_language => 'en',
     model_type => 'nmt'
   ) AS review_en
|> EXTEND AI.CLASSIFY(
     review_en,
     categories => [
       STRUCT('sizing' AS category, 'Fit, dimensions, runs small or large' AS description),
       STRUCT('shipping' AS category, 'Delivery delay, damaged box, carrier issue' AS description),
       STRUCT('quality' AS category, 'Fabric defect, broken zipper, durability' AS description),
       STRUCT('pricing' AS category, 'Value for money, discount, refund amount' AS description)
     ],
     endpoint => 'gemini-3.5-flash-lite'
   ) AS complaint_category
|> EXTEND AI.SCORE(
     ('Rate escalation urgency from 1 (low) to 5 (immediate refund risk):', review_en),
     endpoint => 'gemini-3.5-flash-lite'
   ) AS urgency_score
|> WHERE AI.IF(
     ('Does this review report an actionable product or fulfillment defect?', review_en),
     endpoint => 'gemini-3.5-flash-lite'
   )
|> AGGREGATE
     COUNT(*) AS defect_reviews,
     ROUND(AVG(urgency_score), 2) AS avg_urgency,
     AI.AGG(
       review_en,
       prompt => 'Produce a 2-sentence root-cause brief for merchandising ops.',
       endpoint => 'gemini-3.8-flash'
     ) AS category_brief
   GROUP BY complaint_category
|> ORDER BY defect_reviews DESC;
```

### Why Every Line Matters

- **Pre-Flight `AI.COUNT_TOKENS`:** Measuring tokens on a 50-row slice prevents prompt templates from silently blowing up token spend on full tables.
- **`output_schema` + `temperature: 0.1`:** Forces Gemini to return schema-valid SQL fields (`primary_material`, `target_season`, `has_eco_claim`) instead of freeform prose requiring brittle regex parsing.
- **Category Descriptions via `ARRAY<STRUCT>`:** Giving `AI.CLASSIFY` explicit definitions disambiguates overlapping classes (`sizing` vs. `quality`) without adding verbose few-shot examples to every prompt.
- **Single-STRUCT `AI.IF((...))` and `AI.SCORE((...))`:** Passing a single tuple `('instruction', review_en)` satisfies BigQuery's strict single-argument prompt contract.
- **Bounded `GROUP BY complaint_category` on `AI.AGG`:** Limiting grouping to four retail categories keeps `AI.AGG` well under the `1,000`-group recommendation and `10,000`-token per-group output ceiling.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`01.1`** | Passing `connection_id => 'DEFAULT'` explicitly | SQL dry-run and BigQuery validation error | Default connection is selected by omitting `connection_id`, not by passing a literal `'DEFAULT'` string | Omit `connection_id` for default connections or pass `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}` |
| **`01.2`** | Unbounded freeform JSON parsing without `output_schema` | Markdown JSON code fences break `JSON_VALUE` extraction on 8% of rows | Unconstrained text generation mixes prose and JSON | Specify `output_schema => '...'` on `AI.GENERATE` and keep `max_error_ratio => 0.05` |
| **`01.3`** | Two-argument `AI.IF('Is urgent?', review_text)` | `No matching signature for function AI.IF` | Multi-part prompts require one `STRUCT` argument | Wrap arguments in a tuple: `AI.IF(('Is urgent?', review_text))` |
| **`01.3`** | Grouping `AI.AGG` by `order_id` (`50,000` groups) | Excessive latency, quota throttling, or `10,000`-token output truncation | `AI.AGG` dispatches one summarization hierarchy per group | Aggregate over coarse taxonomy dimensions (`<= 1,000` groups recommended) |
| **`01.4`** | Passing `optimization_mode => 'MINIMIZE_COST'` on `AI.GENERATE` or without `embeddings =>` | `sql_guard` and BigQuery argument rejection | Distillation is exclusive to `AI.IF` and `AI.CLASSIFY` when `embeddings =>` is provided | Precompute embeddings (`text-embedding-005`) and apply `MINIMIZE_COST` strictly on `AI.IF`/`AI.CLASSIFY` over `~3,000+` rows |

## Decision Matrix

| Need | Recommended Operator | Why |
| :--- | :--- | :--- |
| Multi-field typed extraction from text or multimodal docs | `AI.GENERATE` (`output_schema`) | Enforces typed `STRUCT` fields and constrained decoding in one pass |
| Single scalar flag, count, score, or label | `AI.GENERATE_BOOL` / `INT` / `DOUBLE` / `TEXT` | Minimal SQL boilerplate when extracting one scalar column |
| Boolean filtering in `WHERE` (optionally distilled) | `AI.IF((...))` | Prompt-engineered boolean filter supporting `MINIMIZE_COST` with embeddings |
| Fixed-taxonomy categorization (`single` or `multi`) | `AI.CLASSIFY` | Accepts label descriptions (`ARRAY<STRUCT>`) and supports `MINIMIZE_COST` distillation |
| Continuous rubric ranking | `AI.SCORE((...))` | Prompt-engineered `FLOAT64` scoring for prioritization and triage |
| Multi-row grouped executive summaries | `AI.AGG` | Native SQL aggregate scaling up to `20M` rows (`<= 1,000` groups rec.) |
| Fast inline multilingual translation | `AI.TRANSLATE` (`GA`) | Zero connection setup; runs under end-user credentials (`nmt` or `translation-llm`) |
| Pinned custom tuned models or partner/HTTPS endpoints | `CREATE MODEL ... REMOTE` + `ML.GENERATE_TEXT` | Full lifecycle control, explicit Cloud Resource Connection IAM, and Vertex model registry alignment |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets Used | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `01.1_connections_remote_models_and_model_routing` | Default connection omission, Cloud Resource Connection, `CREATE MODEL ... REMOTE` (Gemini, partner/open, tuned, HTTPS), `resolve_model_location()` | `v_ecommerce_products` (`thelook_ecommerce`) | Zero `connection_id => 'DEFAULT'`; global vs. `us-central1` routing verified |
| `01.2_ai_generate_and_structured_outputs` | `AI.GENERATE` (`output_schema`, `model_params`, `max_error_ratio`), `AI.GENERATE_BOOL`/`INT`/`DOUBLE`/`TEXT`, `AI.GENERATE_TABLE` | `v_ecommerce_products` | Typed `STRUCT` fields extracted with zero unhandled `status` failures |
| `01.3_managed_ai_operators_and_pipe_syntax` | `AI.IF((...))`, `AI.CLASSIFY`, `AI.SCORE((...))`, `AI.AGG`, `AI.TRANSLATE`, GoogleSQL pipe syntax `\|>` | `retail_multilingual_reviews` | Single-STRUCT `AI.IF`/`AI.SCORE`; valid pipe syntax parsed by `bq_dry_run.py` |
| `01.4_token_budgeting_distillation_and_ai_finops` | `AI.COUNT_TOKENS`, `MINIMIZE_COST` (`embeddings =>`), `10 MiB` floor, `bq_ai_lab.pricing` | `v_ecommerce_products` + `retail_multilingual_reviews` | `maximum_bytes_billed >= 50 MiB`; `MINIMIZE_COST` guard enforced |

## Self-Check Review Questions

1. **Default Connection Rule:** Why does `AI.GENERATE('Summarize', connection_id => 'DEFAULT')` fail BigQuery SQL validation, and when should you provide an explicit Cloud Resource Connection instead of omitting `connection_id`?
2. **Billing Floor Arithmetic:** A retail query joins `4` small BigQuery tables whose combined physical scan size is `12 MiB`. What is the minimum billed byte count under BigQuery on-demand pricing, and what happens if a script sets `maximum_bytes_billed = 30_000_000`?
3. **Distillation Contract:** An engineer attempts to speed up a 40,000-row `AI.GENERATE` product-description rewrite by adding `optimization_mode => 'MINIMIZE_COST'`. Why does that fail, and which functions actually support `MINIMIZE_COST`?
4. **Translation IAM Boundary:** Contrast the credential model of scalar `AI.TRANSLATE` against remote-model `ML.TRANSLATE` over `CLOUD_AI_TRANSLATE_V3`.

## Worked Review Solutions

1. **Default Connection Rule:** BigQuery treats `'DEFAULT'` as an invalid connection path string; implicit default connections are activated by omitting the `connection_id` argument altogether. Use an explicit Cloud Resource Connection (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`) whenever creating `REMOTE` models, calling tuned/partner/HTTPS endpoints, or enforcing service-account IAM auditing.
2. **Billing Floor Arithmetic:** BigQuery enforces a `10 MiB` minimum per referenced table, so `4` tables bill at least $4 \times 10\text{ MiB} = 40\text{ MiB} = 41{,}943{,}040\text{ bytes}$. Setting `maximum_bytes_billed = 30_000_000` (`~28.6 MiB`) causes BigQuery to abort the job before execution. Keeping `bq_ai_lab`'s `50 MiB` floor (`52_428_800` bytes) prevents false aborts on multi-table joins while capping runaway scans.
3. **Distillation Contract:** `optimization_mode => 'MINIMIZE_COST'` trains an internal lightweight classifier on vector embeddings and is strictly restricted to `AI.IF` and `AI.CLASSIFY` when `embeddings => ...` is supplied (effective above `~3,000` rows). Freeform rewriting with `AI.GENERATE` cannot be distilled into a linear/tree classifier; instead, route high-volume rewrites to `gemini-3.5-flash-lite` and trim prompt tokens using `AI.COUNT_TOKENS`.
4. **Translation IAM Boundary:** Scalar `AI.TRANSLATE` (`GA`) runs under the invoking user's credentials with no Cloud Resource Connection and offers `model_type => 'nmt'` (default) or `'translation-llm'`. Remote `ML.TRANSLATE` requires a `CREATE MODEL ... REMOTE` bound to a Cloud Resource Connection whose managed service account holds `roles/cloudtranslate.user`.

## Official Documentation References

- [BigQuery AI Introduction](https://docs.cloud.google.com/bigquery/docs/ai-introduction)
- [BigQuery Generative AI Overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview)
- [Default Connections in BigQuery](https://docs.cloud.google.com/bigquery/docs/default-connections)
- [Create a Cloud Resource Connection](https://docs.cloud.google.com/bigquery/docs/create-cloud-resource-connection)
- [Choose a Text Generation Function](https://docs.cloud.google.com/bigquery/docs/choose-text-generation-function)
- [AI.GENERATE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate)
- [AI.IF Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-if)
- [AI.CLASSIFY Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify)
- [AI.SCORE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-score)
- [AI.AGG Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-agg)
- [AI.TRANSLATE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-translate)
- [AI.COUNT_TOKENS Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-count-tokens)
- [Optimize AI Functions](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions)
- [Control Generative AI Costs](https://docs.cloud.google.com/bigquery/docs/control-genai-costs)
- [GoogleSQL Pipe Syntax Guide](https://docs.cloud.google.com/bigquery/docs/pipe-syntax-guide)
