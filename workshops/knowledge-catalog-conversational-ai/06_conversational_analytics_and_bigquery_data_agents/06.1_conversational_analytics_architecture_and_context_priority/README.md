# 06.1 — Conversational Analytics Architecture & 3-Tier Context Priority

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Structured Outputs & Function Calling](../../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb)

When an executive asks a BigQuery Data Agent for *"Net Realized Margin by region,"* the model sees competing hints: raw column names, system instructions, catalog descriptions, glossary definitions, and parameterized SQL examples. Without a strict precedence model, the agent blends half-remembered SQL patterns, queries uncertified staging dumps such as `tmp_retail_revenue_dump_v2`, or runs unbounded full-table scans.

This lesson implements the **Conversational Analytics API** architecture (`geminidataanalytics.googleapis.com`), encodes the **3-Tier Context Priority** hierarchy (`P1 -> P2 -> P3`), enforces Data Agent source-count budgets (`<= 20` recommended, `100` datasets / `100` projects hard cap), and locks in the `maximum_bytes_billed >= 50 MiB` (`52_428_800` bytes) cost floor via `DatasourceOptions`.

## 🧠 Intuition First

Think of a Data Agent like an experienced airline pilot flying an instrument approach rather than a tourist reading roadside signs:

1. **P1 — Verified Parameterized SQL (`ExampleQuery` with `@param`)** is the published flight plan. When a question matches an approved KPI template, the agent binds typed parameters (`@region`, `@min_date`, `@segment`) directly into steward-reviewed SQL instead of improvising joins or `WHERE` filters.
2. **P2 — Business Glossaries & Catalog Aspects (`GlossaryTerm`, Dataplex Aspects, `Context.SchemaRelationship`)** are the certified navigation charts. When a user asks a novel ad-hoc slice with no exact P1 template, P2 defines what *"Regulatory Default"* (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) and *"Accrued Interest Rate"* (`int_accr_bp / 10000.0`) mean and which certified tables hold them.
3. **P3 — System Instructions (`system_instruction`)** are general cockpit operating procedures: tone, rounding, currency formatting, refusal policies, and fallback hints. P3 never silently overrides a verified P1 calculation or a canonical P2 glossary definition.

Attaching every table in a warehouse destroys that precision. At 12 tables, schema tokens remain compact and join paths stay unambiguous; at 80 tables with similarly named revenue dumps, candidate-table ambiguity grows quadratically with the number of pairs:

$$N_{\text{pairs}} = \frac{k(k - 1)}{2}$$

```python
# Operational schema-pair growth: 20 sources vs. 100 hard-cap sources
pairs_20 = 20 * 19 // 2    # 190 candidate table pairs (recommended ceiling)
pairs_100 = 100 * 99 // 2  # 4,950 candidate table pairs (26x larger join surface)
```

Keeping each domain Data Agent at `<= 20` curated sources cuts the candidate join surface by 26x compared to the `100`-source hard ceiling while lowering prompt token latency and billing.

## Architecture & Context Resolution Flow

```mermaid
flowchart TD
    Q["User Question (Natural Language)"] --> M{"Matches P1 ExampleQuery?"}
    M -->|"Yes (Highest Priority)"| P1["P1: Parameterized ExampleQuery SQL (@param)"]
    M -->|"No (Ad-hoc Exploration)"| P2["P2: GlossaryTerm + Catalog Aspects + SchemaRelationship"]
    P2 --> P3["P3: System Instructions (Formatting, Tone, Refusals)"]
    P1 --> P3
    P3 --> G["Pre-Execution Guardrails"]
    G --> S1["Source Budget: 1..20 rec (100 hard cap)"]
    G --> S2["sql_guard: Read-Only, Zero Trap/PII Tables"]
    G --> S3["DatasourceOptions: big_query_max_billed_bytes >= 52,428,800 B"]
    S1 --> BQ["BigQuery Execution (kc_ai_workshop)"]
    S2 --> BQ
    S3 --> BQ
```

## 3-Tier Context Priority Specification

The table below maps each priority tier to its authoring artifact, conflict-resolution rule, and concrete `kc_ai_workshop` example.

| Priority | Artifact & Proto Field | Author Owner | Conflict Rule | `kc_ai_workshop` Example |
| :--- | :--- | :--- | :--- | :--- |
| **P1 (Highest)** | `Context.example_queries` (`ExampleQuery` + `QueryParameter`) | Analytics Engineer + Steward | Wins over P2/P3 when intent matches a certified KPI | Net Realized Margin by `@region` excluding `'Cancelled'` and `'Returned'` |
| **P2 (Semantic)** | `Context.glossary_terms` (`GlossaryTerm`), `Context.schema_relationships`, Knowledge Catalog Aspects | Data Steward | Resolves cryptic columns, joins, and certification flags | `dpd_bkt_cd = 'B4' OR woff_flg = 1` for Regulatory Default; `int_accr_bp / 10000.0` |
| **P3 (Behavioral)** | `Context.system_instruction` (YAML or structured Markdown) | App Owner | Governs persona, formatting, citations, and safe refusals | Report USD with two decimals; refuse `thelook_users_copy` and `tmp_retail_revenue_dump_v2` |

## Source Count & BigQuery Cost Guardrails

Two hard operational gates govern every Data Agent specification in this module:

1. **Source Scope Budget (`kc_ai_lab.ca_client.validate_agent_source_count`):** Binding `0` sources or `> 100` sources (the BigQuery Data Agent `100` datasets / `100` projects hard cap) raises `ValueError`. Binding `21..100` sources returns a structured warning recommending domain splitting into separate agents of `<= 20` sources each.
2. **Minimum Cost Guardrail Floor (`kc_ai_lab.config.MIN_BYTES_BILLED`):** `DatasourceOptions.big_query_max_billed_bytes` wraps an `Int64Value` byte cap. Values below `52_428_800` bytes (`50 MiB`) are rejected because BigQuery bills a `10 MiB` minimum per referenced table and multi-table joins trivially cross low single-digit MiB caps; the workshop default is `104_857_600` bytes (`100 MiB`).

Estimated worst-case on-demand scan cost for a single guarded query at \$6.25 per TiB (`1024**4` bytes):

```python
from kc_ai_lab.pricing import estimate_bq_scan_cost_usd
max_cost_50mib = estimate_bq_scan_cost_usd(52_428_800)    # ~$0.000298
max_cost_100mib = estimate_bq_scan_cost_usd(104_857_600)  # ~$0.000596
```

## Hands-On Walkthrough

Inspect the verified P1 SQL templates in [`demo.sql`](./demo.sql), then run [`demo.py`](./demo.py) in plan or dry-run mode before executing against live BigQuery.

### P1 Parameterized KPI Walkthrough

`demo.sql` ships three steward-reviewed KPI templates spanning Retail, FinTech, and Healthcare Operations (100% synthetic non-PHI). Each query isolates certified tables, avoids hardcoded filter literals, and passes `kc_ai_lab.sql_guard.validate_sql_guardrails`:

| Template ID | Target Certified Table(s) | Typed `@param` Inputs | Business Trap Prevented |
| :--- | :--- | :--- | :--- |
| **P1-A** | `kc_ai_workshop.retail_fct_orders_certified` | `@region` (`STRING`), `@start_date` (`DATE`) | Excludes `'Cancelled'` and `'Returned'` orders; avoids duplicated rows in `tmp_retail_revenue_dump_v2` |
| **P1-B** | `kc_ai_workshop.fintech_loan_ledger` | `@prod_seg_cd` (`STRING`) | Distinguishes Regulatory Default (`B4` or `woff_flg = 1`) from 30+ DPD (`B2`–`B4`) and divides `int_accr_bp` by `10000.0` |
| **P1-C** | `hc_encounters`, `hc_readmission_flags`, `hc_provider_dim` | `@network_region` (`STRING`) | Excludes `is_planned_transfer = TRUE` and `'AMA'`, `'EXPIRED'`, `'HOSPICE'` discharges |

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "06.1_conversational_analytics_architecture_and_context_priority",
  "source_budget": {
    "certified_table_count": 9,
    "recommended_max": 20,
    "hard_max": 100,
    "candidate_join_pairs": 36,
    "warnings": []
  },
  "billing_guard": {
    "min_bytes_billed_floor": 52428800,
    "configured_max_bytes_billed": 104857600
  },
  "context_tiers": {
    "P1_example_queries": 3,
    "P2_glossary_terms": 7
  },
  "dry_run_checks": {
    "p1_sql_guardrails": "PASS",
    "trap_table_blocked": true
  }
}
```

### Design Checklist Before Promoting a Data Agent

1. Confirm every referenced table belongs to a curated domain slice (`<= 20` sources recommended; hard stop at `100` datasets / `100` projects).
2. Store recurring executive KPIs as P1 `ExampleQuery` specs with explicit `@param` types rather than burying formulas inside P3 prose.
3. Verify `DatasourceOptions.big_query_max_billed_bytes` is at least `52_428_800` bytes (`50 MiB`) and sized to typical partition scans.
4. Run `validate_sql_guardrails` in CI against every P1 template with `TRAP_TABLES | RESTRICTED_TABLES` blocked.

### Commands

```bash
# 1. Inspect the 3-Tier Context Priority plan (offline, zero network calls)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.1_conversational_analytics_architecture_and_context_priority/demo.py --print-plan

# 2. Validate P1 SQL templates, source budgets, and DatasourceOptions proto (offline)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.1_conversational_analytics_architecture_and_context_priority/demo.py --dry-run

# 3. Run live BigQuery dry-run byte estimation on P1 queries (requires ADC + seeded kc_ai_workshop)
uv run python 06_conversational_analytics_and_bigquery_data_agents/06.1_conversational_analytics_architecture_and_context_priority/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough, including live proto inspection and schema-pair scaling plots.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `resolve_context_priority(p1_examples, p2_terms, p3_instruction, *, question)` — select the winning tier (`P1`, `P2`, or `P3`) deterministically with conflict reporting.
2. `audit_agent_sources(table_refs)` — block trap and restricted tables from `kc_ai_lab.datasets` (`TRAP_TABLES`, `RESTRICTED_TABLES`) and apply `validate_agent_source_count`.
3. `build_guarded_conversation_options(max_bytes_billed)` — enforce `max_bytes_billed >= MIN_BYTES_BILLED` and return a `geminidataanalytics.ConversationOptions` proto with `DatasourceOptions.big_query_max_billed_bytes` set.

Compare your implementation against [`solution.py`](./solution.py) and run `uv run python .../solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Trap-table contamination** | Include `tmp_retail_revenue_dump_v2` in `table_refs` | `sql_guard` emits `BLOCKED_TABLE` (`ok=False`) | Bind only `CERTIFIED_TABLES` tagged `GOLD` in Knowledge Catalog; exclude `BRONZE_ADHOC` |
| **PII table exposure** | Include `thelook_users_copy` or `kc_banking_customers_pii` | Rejected before BigQuery job creation (`0` bytes billed) | Layer 1 Metadata Gate + BigQuery IAM + column-level policy tags |
| **Source sprawl (> 20)** | Attach 35 tables to one global agent | `validate_agent_source_count(35)` emits ambiguity warning | Split by business domain (Retail, FinTech, Insurance, Healthcare Ops) with `<= 20` tables each |
| **Hard-cap overflow (> 100)** | Attach 101 tables | `validate_agent_source_count(101)` raises `ValueError` | Never attach raw projects indiscriminately; curate Context Sets per Data Product |
| **Sub-floor billing cap** | Set `max_bytes_billed = 1_048_576` (`1 MiB`) | `KcAiConfig` and `sql_guard` reject `< 52_428_800` B | Enforce `>= 50 MiB` floor in CI and set `DatasourceOptions.big_query_max_billed_bytes` |
| **Contradictory P3 vs. P1** | System instruction says *"include Cancelled orders"* while P1 excludes them | Silent KPI drift if P1 template is bypassed on phrasings | Audit system instructions against P1 `ExampleQuery` specs during PR review |
| **Unparameterized literals** | Hardcode `region = 'EMEA'` in example SQL | Agent copies literal into `'APAC'` requests or skips template | Declare typed `@region` `QueryParameter` entries on every reusable `ExampleQuery` |

## Key Takeaways

- **P1 wins KPI precision:** Parameterized `ExampleQuery` templates with `@param` placeholders eliminate ad-hoc formula drift on executive metrics.
- **P2 anchors open-ended exploration:** Business Glossaries and Knowledge Catalog aspects give the agent exact definitions for legacy codes (`dpd_bkt_cd`, `int_accr_bp`, `woff_flg`) without stuffing megabytes into system prompts.
- **Curated scope beats warehouse-wide attachment:** Stay at `<= 20` certified sources per Data Agent (hard cap `100` datasets / `100` projects) and always pair agents with `big_query_max_billed_bytes >= 52_428_800`.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — About Context | [About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Knowledge Catalog — Context Sets | [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) |
| Knowledge Catalog — Foundational Data Context | [Establish Foundational Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context) |
| Knowledge Catalog — Business Glossary Quickstart | [Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary) |
| Conversational Analytics — Overview | [Conversational Analytics API Overview](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview) |
| Conversational Analytics — Key Concepts | [Key Concepts](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/key-concepts) |
| Conversational Analytics — Authored Context (BigQuery) | [Author BigQuery Data Agent Context](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq) |
| Conversational Analytics — System Instructions | [Define System Instructions](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-system-instructions) |
| Conversational Analytics — Known Limitations | [Known Limitations](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations) |
| Conversational Analytics — Manage Costs | [Manage Costs](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
