# ADR 01: Generative AI SQL Functions, Connection Governance, and Cost-Aware Model Routing

**Status:** Accepted
**Module Scope:** [`01_generative_ai_and_managed_sql`](../01_generative_ai_and_managed_sql/) (`01.1`–`01.4`) — Retail and Global E-Commerce
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 01](../lectures/01_generative_ai_and_managed_sql.md) | [Cheatsheet 01](../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md)

## Context and Architectural Problem

Retail and global e-commerce platforms accumulate millions of catalog SKUs, vendor feeds, and multilingual customer reviews inside BigQuery. Exporting those tables to external Python inference workers creates four production failures:

1. **Egress and Latency Overhead:** Serializing millions of rows out of BigQuery, batching HTTP calls against Vertex AI, retrying transient rate-limit failures, and writing results back multiplies engineering boilerplate and network egress.
2. **Broken Connection and Prompt Syntax:** Passing literal `connection_id => 'DEFAULT'` fails BigQuery validation because default connections activate when `connection_id` is omitted. Passing two separate positional strings to `AI.IF` or `AI.SCORE` fails SQL compilation because multi-part prompts require a single `STRUCT` argument `((...))`.
3. **Unbounded LLM and Scan Spend:** Invoking an LLM across an entire unpruned table triggers both BigQuery's `10 MiB` per-table minimum scan floor and uncontrolled Vertex AI input/output token spend.
4. **Regional Routing Mismatches:** Mixing global Gemini endpoints (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`) with regional live endpoints (`gemini-3.8-live` in `us-central1`) causes HTTP `404` or quota misrouting unless endpoint resolution is centralized.

## Decision

Standardize Module `01` on BigQuery's managed scalar and table-valued `AI.*` functions composed with GoogleSQL pipe syntax (`|>`), centralized connection governance, mandatory `AI.COUNT_TOKENS` pre-flight budgeting, and strict `optimization_mode => 'MINIMIZE_COST'` distillation rules:

1. **Connection Governance:** Use implicit default connections (omit `connection_id` entirely — never write `connection_id => 'DEFAULT'`) for quickstart scalar calls where end-user or default-connection IAM suffices, and use explicit regional Cloud Resource Connections (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`) backed by `roles/aiplatform.user` whenever invoking `CREATE MODEL ... REMOTE`, partner/open models, tuned endpoints, HTTPS endpoints, or strict IAM audit boundaries.
2. **Canonical Model Routing:** Route high-throughput structured extraction and classification to `gemini-3.5-flash-lite` or `gemini-3.8-flash` on the `global` location, reserve `gemini-4-argon` for multi-constraint reasoning, and pin `gemini-3.8-live` to `us-central1` via `bq_ai_lab.config.resolve_model_location()`.
3. **Operator Selection:** Use `AI.GENERATE` with `output_schema` for typed `STRUCT`/`ARRAY` extraction, typed scalars (`AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`, `AI.GENERATE_TEXT`) for single-field columns, `AI.GENERATE_TABLE` for multi-row tabular expansion, managed operators (`AI.IF((...))`, `AI.CLASSIFY`, `AI.SCORE((...))`, `AI.AGG`) for prompt-engineered analytical logic, and `AI.TRANSLATE` (`GA`, `nmt` default vs. `translation-llm`, running under end-user credentials with no connection required) for scalar multilingual translation.
4. **Pipe Syntax Composition (`|>`):** Express multi-step filter, token-budget, enrich, and aggregate flows linearly with `FROM ... |> WHERE ... |> EXTEND ... |> AGGREGATE ...` so intermediate schemas stay inspectable without nested subqueries.
5. **FinOps and Distillation Guardrails:** Run `AI.COUNT_TOKENS` before bulk generation, enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default), and restrict `optimization_mode => 'MINIMIZE_COST'` strictly to `AI.IF` and `AI.CLASSIFY` calls that pass precomputed `embeddings => ...` over `~3,000+` rows.

## Execution and Routing Topology

```mermaid
flowchart LR
    subgraph Input["1. Retail BigQuery Tables"]
        T1["thelook_ecommerce products view"]
        T2["retail_multilingual_reviews table"]
    end

    subgraph Guard["2. FinOps and Static Validation Gate"]
        G1["bq_ai_lab.sql_guard - no DEFAULT literal, single-STRUCT AI.IF"]
        G2["AI.COUNT_TOKENS pre-flight token estimator"]
        G3["maximum_bytes_billed >= 50 MiB cap"]
    end

    subgraph Routing["3. Connection and Model Router"]
        C0["Implicit Default Connection - omit connection_id"]
        C1["Cloud Resource Connection - roles/aiplatform.user"]
        C2["End-User Credentials - AI.TRANSLATE nmt or translation-llm"]
        M1["global - gemini-3.8-flash and gemini-3.5-flash-lite"]
        M2["global - gemini-4-argon complex reasoning"]
        M3["Distilled Local Classifier - MINIMIZE_COST with embeddings"]
    end

    subgraph Output["4. Linear Pipe Output"]
        P1["Typed STRUCT columns via output_schema"]
        P2["Aggregated themes via AI.AGG <= 1000 groups"]
    end

    Input --> G1
    G1 --> G2
    G2 --> G3
    G3 --> C0
    G3 --> C1
    G3 --> C2
    C0 --> M1
    C1 --> M1
    C1 --> M2
    C1 --> M3
    M1 --> P1
    M2 --> P1
    M3 --> P1
    C2 --> P1
    P1 --> P2
```

## Function and Distillation Sequence

The sequence below captures the pre-flight dry-run, token budget estimation, and guarded execution path enforced by `bq_ai_lab.sql_runner` across Module `01`.

```mermaid
sequenceDiagram
    autonumber
    participant Caller as "Lesson Script or Notebook"
    participant Guard as "bq_ai_lab.sql_guard"
    participant BQ as "BigQuery Engine - US"
    participant Vertex as "Vertex AI Global Endpoint"

    Caller->>Guard: "Validate SQL syntax and guardrails"
    Guard-->>Caller: "Pass - no DEFAULT literal, valid MINIMIZE_COST"
    Caller->>BQ: "Dry-run query with QueryJobConfig(dry_run=True)"
    BQ-->>Caller: "total_bytes_processed and billed 10 MiB floor"
    Caller->>BQ: "Execute AI.COUNT_TOKENS on bounded sample"
    BQ-->>Caller: "Estimated input tokens and USD cost"
    Caller->>BQ: "Execute pipe query with maximum_bytes_billed >= 50 MiB"
    BQ->>Vertex: "Batched inference to gemini-3.8-flash or distilled model"
    Vertex-->>BQ: "Structured JSON matching output_schema"
    BQ-->>Caller: "Typed SQL columns plus status and full_response"
```

## Alternatives Considered and Decision Matrix

The table compares BigQuery's generative SQL families and distillation modes across cost, schema guarantees, and hard limits.

| Pattern | Launch Stage | Connection Requirement | Schema Control | Distillation (`MINIMIZE_COST`) | Key Platform Limits |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **`AI.GENERATE`** | GA | Optional (omit for default or pass Cloud Resource connection) | `output_schema => 'field TYPE, ...'` | Not supported | Per-row latency scales with prompt length; inspect `status` and `max_error_ratio` |
| **`AI.GENERATE_BOOL` / `INT` / `DOUBLE` / `TEXT`** | GA | Optional | Single scalar SQL type | Not supported | Best for single-attribute enrichment; pair with `max_error_ratio` |
| **`AI.IF((...))` and `AI.SCORE((...))`** | GA | Optional | `BOOL` (`AI.IF`) / `FLOAT64` (`AI.SCORE`) | `AI.IF` only (requires `embeddings =>`) | Multi-part prompts MUST be wrapped in one `STRUCT`: `AI.IF(('Is urgent:', text))` |
| **`AI.CLASSIFY`** | GA | Optional | `STRING` (`single`) or `ARRAY<STRING>` (`multi`) | Supported (requires `embeddings =>`) | Accepts `ARRAY<STRING>` or `ARRAY<STRUCT<STRING, STRING>>`; effective at `~3,000+` rows |
| **`AI.AGG`** | GA | Optional | `STRING` summary per group | Not supported | Up to `20M` rows for text/single image; `<= 1,000` groups recommended; `10,000`-token output cap per group |
| **`AI.TRANSLATE`** | GA | None (uses end-user credentials) | `STRING` translated text | Not supported | `model_type` supports `nmt` (default) or `translation-llm`; contrast with remote `ML.TRANSLATE` (`roles/cloudtranslate.user`) |
| **`ML.GENERATE_TEXT`** | GA | Explicit `CREATE MODEL ... REMOTE` | `STRING` or `JSON` payload | Not supported | Required when pinning custom Vertex AI model versions, tuned adapters, or partner/open endpoints |

## Reference SQL Pattern

```sql
FROM `my-project-id.bq_ai_workshop.retail_multilingual_reviews`
|> WHERE review_date >= DATE '2026-10-01'
|> LIMIT 25
|> EXTEND AI.TRANSLATE(
     review_text,
     target_language => 'en'
   ) AS review_en
|> EXTEND AI.CLASSIFY(
     review_en,
     categories => ['sizing', 'shipping', 'quality', 'pricing'],
     endpoint => 'gemini-3.5-flash-lite'
   ) AS primary_topic
|> EXTEND AI.IF(
     ('Does this customer review request a refund or replacement?', review_en),
     endpoint => 'gemini-3.5-flash-lite'
   ) AS needs_refund
|> AGGREGATE
     COUNT(*) AS review_count,
     AI.AGG(
       review_en,
       prompt => 'Summarize recurring customer complaints in two bullet points.',
       endpoint => 'gemini-3.8-flash'
     ) AS executive_summary
   GROUP BY primary_topic;
```

## Security, IAM, and FinOps Guardrails

1. **Billing Project Isolation:** Queries reading `bigquery-public-data.thelook_ecommerce` always create BigQuery jobs inside the caller's project (`bq_ai_lab.datasets.build_billing_project_kwargs`).
2. **Minimum Join Cap (`50 MiB`):** Because BigQuery bills a `10 MiB` minimum per referenced table, setting a `10 MiB` cap breaks multi-table joins; `bq_ai_lab.config.MIN_BYTES_BILLED = 52_428_800` rejects caps below `50 MiB`.
3. **Exclusive `MINIMIZE_COST` Guard:** `bq_ai_lab.sql_guard` fails validation whenever `optimization_mode => 'MINIMIZE_COST'` appears outside `AI.IF` or `AI.CLASSIFY`, or when `embeddings =>` is omitted, because the BigQuery distiller trains a lightweight classifier directly over the supplied embeddings.
4. **Zero Connection Literal Anti-Pattern:** Both `tools/bq_dry_run.py` and `bq_ai_lab.sql_guard` reject `connection_id => 'DEFAULT'` so students learn the valid default-connection omission syntax.

## Anti-Patterns and Remediation

1. **Anti-Pattern — Two-Argument `AI.IF('prompt', col)` or `AI.SCORE('rubric', col)`:** Fails SQL compilation with a signature error. Wrap the prompt and column inside a single tuple `AI.IF(('Is this review urgent?', review_text))`.
2. **Anti-Pattern — Calling `AI.AGG` Over High-Cardinality `user_id` Groups:** Exceeding `1,000` groups multiplies LLM invocations and risks hitting the `10,000`-token output cap or quota ceilings. Group by coarse operational dimensions (`category`, `region`, `primary_topic`).
3. **Anti-Pattern — Running Bulk `AI.GENERATE` Without `AI.COUNT_TOKENS`:** Prompts with verbose JSON or HTML descriptions silently triple token spend. Run `AI.COUNT_TOKENS` on a `TABLESAMPLE` or `LIMIT` slice and compute projected spend via `bq_ai_lab.pricing.estimate_workload_cost()` first.

## Module 01 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `01.1_connections_remote_models_and_model_routing` | Default connection omission vs. Cloud Resource Connections, `CREATE MODEL ... REMOTE` (Gemini, open/partner, tuned, HTTPS), global vs. regional routing |
| `01.2_ai_generate_and_structured_outputs` | `AI.GENERATE` `output_schema`, `model_params`, `max_error_ratio`, typed scalars (`BOOL`/`INT`/`DOUBLE`/`TEXT`), `AI.GENERATE_TABLE` |
| `01.3_managed_ai_operators_and_pipe_syntax` | `AI.IF((...))`, `AI.CLASSIFY`, `AI.SCORE((...))`, `AI.AGG`, `AI.TRANSLATE` chained with GoogleSQL pipe syntax `\|>` |
| `01.4_token_budgeting_distillation_and_ai_finops` | `AI.COUNT_TOKENS`, `MINIMIZE_COST` distillation with `embeddings =>`, `10 MiB` floor, `bq_ai_lab.pricing` cost audit |

## Official Documentation References

- [BigQuery Generative AI Overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview)
- [Choose a Text Generation Function](https://docs.cloud.google.com/bigquery/docs/choose-text-generation-function)
- [Default Connections in BigQuery](https://docs.cloud.google.com/bigquery/docs/default-connections)
- [Create a Cloud Resource Connection](https://docs.cloud.google.com/bigquery/docs/create-cloud-resource-connection)
- [AI.GENERATE Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate)
- [AI.IF Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-if)
- [AI.CLASSIFY Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify)
- [AI.SCORE Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-score)
- [AI.AGG Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-agg)
- [AI.TRANSLATE Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-translate)
- [AI.COUNT_TOKENS Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-count-tokens)
- [Optimize AI Functions (`MINIMIZE_COST`)](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions)
- [Control Generative AI Costs](https://docs.cloud.google.com/bigquery/docs/control-genai-costs)
- [Work with Pipe Query Syntax](https://docs.cloud.google.com/bigquery/docs/pipe-syntax-guide)
