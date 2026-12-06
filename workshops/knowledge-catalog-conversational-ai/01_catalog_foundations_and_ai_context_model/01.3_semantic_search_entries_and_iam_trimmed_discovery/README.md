# Lesson 01.3 — Semantic Search Entries & IAM-Trimmed Discovery

Before an analytics agent can inspect a table's schema or write a single line of GoogleSQL, it has to find the right tables out of hundreds or thousands in an organization. Probing `INFORMATION_SCHEMA.TABLES` and `INFORMATION_SCHEMA.COLUMNS` inside BigQuery burns query slots, ignores business semantics, misses custom certification aspects, and fails whenever assets span multiple projects or regions. `CatalogServiceClient.search_entries` replaces ad-hoc SQL probing with sub-second, IAM-trimmed hybrid keyword and semantic discovery.

**Foundations Bridge:** [04 · Context Engineering: Token Budgets, Pruning and Sub-Agent Isolation](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) explains why high-precision retrieval is the highest-leverage lever for preventing context pollution in LLM agents.

## 🧠 Intuition First

Suppose a finance stakeholder asks: *"Show me non-performing SME loans and accrued coupon rates by origination quarter."* Look at the actual schema of `kc_ai_workshop.fintech_loan_ledger`:

- None of the words `non-performing`, `coupon`, or `quarter` appear in the column names (`dpd_bkt_cd`, `woff_flg`, `int_accr_bp`, `orig_dt`, `prod_seg_cd`).
- Meanwhile, a naive `SELECT table_name FROM region-us.INFORMATION_SCHEMA.TABLES WHERE table_name LIKE '%revenue%'` for a retail question happily returns `tmp_retail_revenue_dump_v2` alongside `retail_fct_orders_certified`, because `INFORMATION_SCHEMA` has zero awareness of `official-data-product-spec` or `kc-data-sensitivity`.

Knowledge Catalog's `search_entries` combines two complementary retrieval mechanisms in one RPC:

1. **Structured Predicates (Exact Precision):** Narrow the search universe deterministically by platform (`system=BIGQUERY`), object kind (`type=bigquery-table`), dataset hierarchy (`parent:kc_ai_workshop`), column substring (`column:dpd_bkt_cd`), and typed custom aspect filters (`aspect:...is_certified=true`).
2. **Semantic Search (`semantic_search=True`, High Recall):** Match natural-language user intent against entry descriptions, overviews, column metadata, and linked glossary context even when the user says *"delinquent credit exposure"* instead of `dpd_bkt_cd`.

```mermaid
flowchart LR
    Q["User Prompt + Policy Filters"] --> R["SearchEntriesRequest (locations/global, semantic_search=True)"]
    R --> P["Structured Predicates (system=, type=, parent:, aspect:)"]
    R --> V["Semantic Intent Matching (Descriptions & Glossary)"]
    P --> F["Candidate Intersection"]
    V --> F
    F --> IAM["Read-Time IAM Trimming (Caller Credentials)"]
    IAM --> OUT["Top-K Accessible Entries (page_size <= 10)"]
    IS["INFORMATION_SCHEMA Probing"] -.Blocked by sql_guard.-> DENY["Rejected at 0 B Billed"]
```

## Search Syntax Predicates Reference

Every structured predicate in `SearchEntriesRequest.query` evaluates server-side before returning candidates. Spaces act as implicit `AND`; use `OR`, parentheses `(...)`, and leading `-` for negation.

| Predicate | Example Query Fragment | What It Matches |
| :--- | :--- | :--- |
| `system=` | `system=BIGQUERY` | Assets ingested from a specific source system (exact match). |
| `type=` | `type=bigquery-table` | Entries matching an `EntryType` short ID or alias (`bigquery-table`, `bigquery-view`, `bigquery-dataset`). |
| `parent:` | `parent:kc_ai_workshop` | Entries whose parent hierarchy (such as dataset name) contains the token. |
| `column:` | `column:dpd_bkt_cd` | Tables or views containing a schema field matching the name or substring. |
| `aspect:` | `aspect:myproj.global.official-data-product-spec.is_certified=true` | Entries carrying a specific custom aspect field value (`=`, `!=`, `<`, `<=`, `>`, `>=`, `:`). |
| Negation `-` | `-aspect:myproj.global.kc-data-sensitivity.classification=RESTRICTED_PII` | Excludes entries tagged with a prohibited sensitivity enum. |
| Grouping `(...)` | `(type=bigquery-table OR type=bigquery-view)` | Combines alternate types alongside mandatory `AND` policy constraints. |
| Scope field | `scope="projects/myproj"` | Restricts the RPC to a project or organization without cluttering the query string. |

### Constructing `SearchEntriesRequest` in Python

Always target `locations/global` on `SearchEntriesRequest.name` and instantiate the client via `get_catalog_client(cfg)` so user ADC quota headers are attached cleanly:

```python
from google.cloud import dataplex_v1
from kc_ai_lab.catalog_ops import get_catalog_client

client = get_catalog_client(cfg)
request = dataplex_v1.SearchEntriesRequest(
    name=f"projects/{cfg.project_id}/locations/global",
    scope=f"projects/{cfg.project_id}",
    query="retail net realized margin system=BIGQUERY type=bigquery-table parent:kc_ai_workshop",
    page_size=10,
    semantic_search=True,
)
response = client.search_entries(request=request)
for item in response.results:
    entry = item.dataplex_entry
    print(entry.name, "|", entry.fully_qualified_name)
```

Notice the `SearchEntriesRequest` proto fields in `google-cloud-dataplex==2.22.0`: `name`, `query`, `page_size`, `page_token`, `order_by`, `scope`, and `semantic_search`. Each `SearchEntriesResult` returns `linked_resource`, `dataplex_entry`, and `snippets` (useful for search explainability when debugging why an entry ranked high or low).

## IAM-Trimmed Results by Design

A critical enterprise security mistake is running discovery through an over-privileged service account that holds `roles/bigquery.admin` across the entire organization, then pasting restricted table names into an LLM prompt for a junior analyst. Even if BigQuery later blocks `SELECT`, the agent has already leaked confidential table and column names (for example, `ma_acquisition_targets_2027`).

Knowledge Catalog enforces **read-time IAM trimming** on `search_entries`:

- Every candidate entry is evaluated against the **calling principal's** IAM permissions (`bigquery.tables.get` for `@bigquery` tables, `dataplex.entries.get` for custom entry groups, and `dataplex.aspectTypes.get` / view rights for restricted aspects).
- Entries the caller cannot view are omitted silently before pagination completes—the API never reveals whether an unauthorized table exists.
- In production conversational architectures (Modules 07 and 08), combine IAM trimming with **OAuth user-delegated credentials** so discovery respects each human caller's exact permissions rather than a shared admin key.

> [!IMPORTANT]
> **IAM Trimming Complements Sensitivity Aspects:** An analyst or data engineer in a dev sandbox may legitimately hold `roles/bigquery.dataViewer` on `kc_ai_workshop.thelook_users_copy`, so IAM alone will not hide that table from their agent. Pair IAM trimming with `-aspect:...classification=RESTRICTED_PII` and the Layer 1 SQL guardrail (`blocked_tables=RESTRICTED_TABLES`) for defense in depth.

## Recall & Latency Tuning vs `INFORMATION_SCHEMA` Probing

Choosing between keyword search, semantic search, and predicate tightness is a classic precision-recall-latency trade-off:

| Dimension | `INFORMATION_SCHEMA` Probing | Keyword `search_entries` | Hybrid `search_entries(semantic_search=True)` |
| :--- | :--- | :--- | :--- |
| **Query Cost** | Consumes BigQuery slots / bytes billed (minimum 10 MiB per referenced view on demand). | Included catalog RPC; `0 B` BigQuery scan. | Included catalog RPC; `0 B` BigQuery scan. |
| **Cross-System Reach** | Single BigQuery region per query. | Unified across BigQuery, Cloud Storage, Looker, dbt, Snowflake, Databricks, SAP BDC. | Unified across catalog systems with conceptual intent ranking. |
| **Custom Aspects** | Not visible in `INFORMATION_SCHEMA`. | Full `aspect:` equality, range, and negation filters. | Combines `aspect:` hard gates with natural-language ranking. |
| **Semantic Synonyms** | Exact string/regex only (`LIKE '%margin%'`). | Token & stem match. | Matches conceptual phrasing to descriptions and glossary terms. |
| **Workshop Policy** | **Blocked** (`check_fqn_allowed` + `sql_guard`). | Allowed for exact ID/column lookups. | Default agent discovery mode. |

### Practical Tuning Guidelines

1. **Cap `page_size` at `10` for Agent Loops:** `CatalogServiceClient.lookup_context` (Lesson 01.4) accepts at most `10` resources per call (`MAX_LOOKUP_CONTEXT_RESOURCES = 10`). Setting `page_size=10` avoids fetching pages you cannot forward to `lookup_context` without truncation.
2. **Always Set `scope`:** Leaving `scope` unset searches every accessible project across the organization, inflating tail latency and surfacing personal scratch datasets. Pass `scope=f"projects/{cfg.project_id}"` (or an organization folder/project allowlist).
3. **Avoid Hard `order_by` with Semantic Queries:** Passing `order_by="last_modified_timestamp"` overrides semantic relevance ordering. Let default relevance rank results when `semantic_search=True`, and fall back to deterministic `order_by` only for governance inventory jobs.
4. **Separate Exact Column Lookups from Natural-Language Prompts:** When a user explicitly names `dpd_bkt_cd`, run a crisp structured query (`column:dpd_bkt_cd system=BIGQUERY`) with `semantic_search=False` for fastest latency and deterministic recall.
5. **Measure Recall@K Offline:** Compute simple top-K recall directly in Python whenever you add descriptions or aspects:

```python
def recall_at_k(expected: set[str], returned: list[str], k: int = 5) -> float:
    return len(expected.intersection(returned[:k])) / max(1, len(expected))
```

## Blocking `INFORMATION_SCHEMA` with `kc_ai_lab`

Both `kc_ai_lab.catalog_ops.check_fqn_allowed` and `kc_ai_lab.sql_guard.validate_sql_guardrails` reject `INFORMATION_SCHEMA` references—including comment-split obfuscation such as `` `kc_ai_workshop`./*bypass*/INFORMATION_SCHEMA.TABLES ``—in linear time before any BigQuery job is submitted:

```python
from kc_ai_lab.sql_guard import validate_sql_guardrails

res = validate_sql_guardrails("SELECT table_name FROM `kc_ai_workshop.INFORMATION_SCHEMA.TABLES`")
assert not res.ok
assert any(v.code == "INFORMATION_SCHEMA_BLOCKED" for v in res.violations)
```

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Builds structured and semantic `SearchEntriesRequest` protos, demonstrates `INFORMATION_SCHEMA` blocking, and runs live `search_entries` queries against `kc_ai_workshop` (measuring live latency in milliseconds). |
| [`demo.ipynb`](./demo.ipynb) | Five-runtime interactive notebook comparing structured predicates vs `semantic_search=True`, inspecting returned FQNs and snippets, and testing blocked `INFORMATION_SCHEMA` probes. |
| [`exercise.py`](./exercise.py) | Learner stubs for composing safe certified search queries, sanitizing user-supplied predicate fragments, and computing `recall_at_k` / `mrr`. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live `search_entries` checks. |

```bash
uv run python -B 01_catalog_foundations_and_ai_context_model/01.3_semantic_search_entries_and_iam_trimmed_discovery/demo.py --print-plan
uv run python -B 01_catalog_foundations_and_ai_context_model/01.3_semantic_search_entries_and_iam_trimmed_discovery/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.3_semantic_search_entries_and_iam_trimmed_discovery/demo.py
```

## 💥 Break-It & Production Guardrails

- **Search Predicate Injection from User Input:** Never concatenate raw untrusted text containing `OR` or `-aspect:` directly into a structured query without wrapping user intent cleanly or validating tokens. If a user writes `margin OR system=BIGQUERY`, ungrouped `OR` can bypass your mandatory `-aspect:...classification=RESTRICTED_PII` clause! Wrap free-text terms in parentheses `(<user_text>)` followed by mandatory top-level policy predicates, and **always** re-verify returned entries in Layer 1 code.
- **Over-Filtering Before Aspects Exist:** Filtering on `aspect:{project}.global.official-data-product-spec.is_certified=true` before running aspect enrichment returns `0` results cleanly (not an error). Distinguish empty catalog results due to missing aspects from missing BigQuery datasets by testing a fallback inventory query with `parent:kc_ai_workshop system=BIGQUERY` during diagnostics.
- **Wrong Location on `SearchEntriesRequest.name`:** Setting `name="projects/{proj}/locations/us"` instead of `locations/global` breaks global cross-region semantic search. Always pass `locations/global` for `search_entries` even when your BigQuery dataset lives in `US`.
- **Ignoring `response.unreachable`:** In multi-region organizations, partial outages or VPC-SC boundaries populate `response.unreachable`. Log `list(response.unreachable)` in telemetry so missing tables are diagnosed as reachability failures rather than absent data.
- **Falling Back Silently to `INFORMATION_SCHEMA`:** Never write an `except` block that falls back to `SELECT * FROM region-us.INFORMATION_SCHEMA.COLUMNS` when `search_entries` returns empty. Return an explicit `no_certified_asset_found` signal instead so governance policies remain fail-closed.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Search Architecture | [About Search](https://docs.cloud.google.com/knowledge-catalog/docs/about-search) |
| Searching Assets | [Search for Resources](https://docs.cloud.google.com/knowledge-catalog/docs/search-assets) |
| Predicate Grammar | [Search Syntax](https://docs.cloud.google.com/knowledge-catalog/docs/search-syntax) |
| Keyword vs Semantic | [Keyword Search](https://docs.cloud.google.com/knowledge-catalog/docs/keyword-search) |
| Ranking Diagnostics | [Search Explainability](https://docs.cloud.google.com/knowledge-catalog/docs/search-explainability) |
| IAM Trimming Rules | [IAM and Access Control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) |

## Next Lesson

Continue to [Lesson 01.4 — Lookup Context YAML Compression & Token Budgets](../01.4_lookup_context_yaml_compression_and_token_budgets/README.md) to take the top-K entry resource names returned by `search_entries` and compress them into token-efficient YAML within an explicit `context_budget`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
