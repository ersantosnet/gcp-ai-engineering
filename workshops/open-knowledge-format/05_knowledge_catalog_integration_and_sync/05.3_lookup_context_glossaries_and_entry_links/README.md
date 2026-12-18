# 05.3 — `lookupContext`, Glossaries, `EntryLink`s & IAM Traps

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [04 · Semantic search from scratch ⚡](../../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb) · **Module Hub:** [Module 05 — Knowledge Catalog Integration & Sync](../README.md) · **Lecture:** [Lecture 05](../../lectures/05_knowledge_catalog_integration_and_sync.md) · **Cheatsheet:** [Path A vs. Path B & IAM](../../cheatsheets/04_knowledge_catalog_path_a_vs_path_b_and_iam.md)

Syncing OKF concepts into Google Cloud Knowledge Catalog is only half the story. The payoff arrives at **query time**, when an analytical agent discovers relevant assets, narrows them into a compact token-budgeted context bundle, resolves canonical business terms and verified join paths, and generates governed BigQuery SQL — without leaking cross-project data, tripping IAM blind spots, or hitting `404 NotFound` on freshly created BigQuery tables.

This lesson implements the **Knowledge Catalog retrieval triad**, documents exact governance limits for **Business Glossaries**, **`schema-join` / `definition` `EntryLink`s**, and **Data Products**, demonstrates **four high-severity IAM and async `@bigquery` Break-It traps**, and pairs every retrieval check with guarded GoogleSQL in [`demo.sql`](./demo.sql).

## 🧠 Intuition First

Think of enterprise catalog retrieval like a three-stage search funnel rather than a single giant `SELECT * FROM INFORMATION_SCHEMA.COLUMNS` dump:

1. **Stage 1 — Broad IAM-Trimmed Discovery (`searchEntries`):** Combines structured predicates (`parent:`, `aspect:`, `system=BIGQUERY`) with hybrid ranking. Hard result caps are **`500`** items for keyword-only search (`semanticSearch=false`) and **`100`** items for semantic search (`semanticSearch=true`).
2. **Stage 2 — Token-Budgeted Compression (`lookupContext`):** Compresses **`1` to `10` entry resource names** (`MAX_LOOKUP_CONTEXT_RESOURCES = 10`) into structured `yaml` (default), `xml`, or `json` governed by a soft `context_budget`. Passing `11` resources fails immediately.
3. **Stage 3 — Authoritative Verification (`entries.get(view=ALL)`):** Hydrates full `okf-concept-v03` aspect metadata (trust tier, `verified[]` recency, `stale_after`, and `Attested Computation` parameters) strictly for the winning 1–3 candidates before writing SQL.

Why is a three-stage funnel so much cheaper and more accurate than stuffing raw schemas into the prompt? If an estate contains $N = 2{,}000$ tables with average metadata size $\bar{s} = 2{,}500$ chars, raw injection requires $5{,}000{,}000$ chars, whereas narrowing to $k \le 10$ entries bounded by `context_budget` $B = 4{,}000$ chars achieves a compression factor of:

$$\text{Context Compression} = \frac{N \cdot \bar{s}}{\min(k \cdot \bar{s}, B)} = \frac{2{,}000 \times 2{,}500}{4{,}000} = 1{,}250\times$$

```python
from okf_lab.catalog_bridge import MAX_LOOKUP_CONTEXT_RESOURCES, SCHEMA_JOIN_PRECEDENCE

assert MAX_LOOKUP_CONTEXT_RESOURCES == 10
assert SCHEMA_JOIN_PRECEDENCE == ("USER", "TABLE_CONSTRAINTS", "QUERY_HISTORY", "AGENT")
```

Just as important as retrieval efficiency is **join authority**: when four signals disagree on how `orders` joins to `order_lines`, Knowledge Catalog resolves `schema-join` `EntryLink`s strictly in priority order **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`**.

## Retrieval Triad, Governance Entities & FQN Guard Architecture

```mermaid
flowchart TB
    Q["User Question: Q4 Acme Retail Gross Margin"] --> S1["1. searchEntries: <= 500 keyword or <= 100 semantic (IAM-trimmed)"]
    S1 --> S2["2. lookupContext: 1..10 resources in yaml/xml/json + soft context_budget"]
    S2 --> S3["3. entries.get(view=ALL): Verify okf-concept-v03 Trust, Freshness and Attester"]
    S2 --> ENT["Linked Context: Glossaries (definition), schema-join EntryLinks, Data Products"]
    S3 --> FQN["4. SQL & FQN Guard: canonicalize_googlesql + check_fqn_allowed (Block INFORMATION_SCHEMA)"]
    ENT --> FQN
    FQN --> SQL["Validated Parameterized GoogleSQL (demo.sql)"]
```

### Enterprise Metadata Construct Limits

| Construct | Hard Limits & Quotas | Merge / Resolution Rule |
| :--- | :--- | :--- |
| **`searchEntries`** | **`500`** keyword-only (`semanticSearch=false`) · **`100`** semantic (`semanticSearch=true`) | IAM-trimmed at query time; combines structured predicates (`aspect:`, `parent:`) with semantic search |
| **`lookupContext`** | **`1` to `10`** entry resource names per call · formats: `yaml`, `xml`, `json` | Honors soft `context_budget`; fails fast if `len(resources) > 10` |
| **Business Glossaries** | **`5,000`** terms · **`200`** categories · **`3`** nested levels (`120 KB` Overview, `1 KB` Description) | Attached to physical columns via `definition` `EntryLink`s; Context Set definitions take precedence over glossary terms on conflict |
| **`EntryLink` & `schema-join`** | Max **`1`** system aspect per link · **zero self-links** (`source != target`) | `schema-join` merge precedence: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`** |
| **Data Products** | **`1,000`** / project / region · **`10`** assets added per call · **`50`** max assets · **`3`** max access groups | Assets must match the Data Product's region; links to context sets via `additional_context` |

### Four Critical IAM & Async `@bigquery` Break-It Traps

> [!WARNING]
> **Trap 1 — No Entry-Level ACLs & `roles/viewer` Export Exposure:** Knowledge Catalog enforces IAM strictly at the **`EntryGroup`** boundary, never per individual entry. Moreover, project-level **`roles/viewer`** is a strict superset of `roles/dataplex.catalogViewer` that also grants **`dataplex.entryGroups.export`**. Any principal holding project Viewer can both read and bulk-export every concept inside the group. Always place restricted financial or HR concepts inside a separate `EntryGroup`.

> [!WARNING]
> **Trap 2 — Creator-Only `contentAdmin` Lock-In & Missing `entryLinks.get`:** On Preview Context Sets, the first `kcmd push` grants `roles/dataplex.contentAdmin` **exclusively to the creator** — neither project Viewer nor `catalogAdmin` inherits read access. Worse, `roles/dataplex.contentUser` intentionally omits `dataplex.entryLinks.get`, so read-only agents fail silently when reading `schema-join` or glossary `definition` links unless paired with **`roles/dataplex.contentUser` + `roles/dataplex.catalogViewer`**.

- **Trap 3 — Async `@bigquery` Ingestion Lag & Lowercase Location (`us`):** When Terraform or BigQuery creates `okf_workshop.orders`, its system entry under `projects/<project>/locations/us/entryGroups/@bigquery/entries/...` registers asynchronously (notice lowercase multi-region **`us`**, not `US`!). Calling `lookup_entry` immediately throws `404 NotFound`. `okf_lab.catalog_bridge.wait_for_bigquery_entry()` retries `NotFound` with exponential backoff (`sleep_fn` injectable for instant offline verification).
- **Trap 4 — `INFORMATION_SCHEMA` & Cross-Project 3-Part FQN Exfiltration (`F-06`):** An agent bypassing Knowledge Catalog might attempt `` SELECT * FROM `secret-prod.okf_workshop.orders` `` or `` SELECT * FROM `my-project-id.okf_workshop.INFORMATION_SCHEMA.TABLES` ``. `canonicalize_googlesql()` blocks bare and backticked `INFORMATION_SCHEMA`, while `extract_sql_table_fqns()` + `check_fqn_allowed()` fail closed on any unauthorized 3-part project ID.

## Hands-On Walkthrough

Inspect [`demo.sql`](./demo.sql) and run [`demo.py`](./demo.py) in default `--dry-run` mode to exercise all four mechanisms completely offline:

1. **Retrieval Triad (`lookup_entry_context`):** Query a clean local catalog adapter for `okf-retail-v03` entries in `yaml` format with `context_budget=2000`, then confirm passing `11` resources raises `ValueError`.
2. **Governance Rules & `schema-join` Precedence:** Resolve competing join specs across `AGENT`, `QUERY_HISTORY`, `TABLE_CONSTRAINTS`, and `USER` using `SCHEMA_JOIN_PRECEDENCE`, confirming `USER` wins deterministically, and reject a self-link (`source == target`).
3. **Async `@bigquery` Lag Retry (`wait_for_bigquery_entry`):** Simulate `2` transient `NotFound` responses on `projects/my-project-id/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/my-project-id/datasets/okf_workshop/tables/orders` and verify exponential backoff succeeds on attempt `3` (with instant `sleep_fn`).
4. **IAM Break-It & `demo.sql` FQN Audit:** Evaluate `roles/viewer` export exposure and `contentUser` + `catalogViewer` link access, canonicalize every statement in [`demo.sql`](./demo.sql), and confirm `INFORMATION_SCHEMA` and cross-project `other-prod.okf_workshop.orders` raise `SqlGuardError`.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "05.3_lookup_context_glossaries_and_entry_links",
  "dry_run": true,
  "lookup_context_demo": {
    "requested_count": 3,
    "context_chars": 362,
    "eleven_resource_cap_blocked": "`lookup_context` accepts at most 10 resources; received 11."
  },
  "schema_join_precedence": ["USER", "TABLE_CONSTRAINTS", "QUERY_HISTORY", "AGENT"],
  "async_bigquery_retry": {
    "dataplex_entry_location": "us",
    "attempts_used": 3,
    "backoff_delays_s": [0.5, 1.0],
    "resolved_state": "REGISTERED"
  },
  "demo_sql_audit": [
    {"statement_index": 1, "validated_fqns": ["okf_workshop.orders", "okf_workshop.order_lines", "okf_workshop.products", "okf_workshop.fulfillment_costs", "okf_workshop.shipping_costs", "okf_workshop.payment_fees"]},
    {"statement_index": 2, "validated_fqns": ["my-project-id.okf_workshop.orders"]}
  ]
}
```

### IAM Verification Checklist

Before granting an AI agent read access to Knowledge Catalog:

1. **Audit `EntryGroup` boundaries:** Confirm sensitive financial, HR, or PII concepts do not share an `EntryGroup` with general-audience catalogs accessible to project `roles/viewer`.
2. **Pair Context Set roles:** Verify every read-only Context Set agent holds **both** `roles/dataplex.contentUser` and `roles/dataplex.catalogViewer` so `dataplex.entryLinks.get` succeeds.
3. **Add a secondary Context Set steward:** Never leave a Preview Context Set owned solely by the original creator's `roles/dataplex.contentAdmin`.
4. **Enforce SQL FQN allowlists:** Run `canonicalize_googlesql()` and `check_fqn_allowed()` on every generated query before execution.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 05.3 retrieval triad, retry, IAM, and demo.sql audit offline
uv run python 05_knowledge_catalog_integration_and_sync/05.3_lookup_context_glossaries_and_entry_links/demo.py --dry-run

# 2. Validate demo.sql via the repository GoogleSQL offline validator
cd ../.. && tools/.venv/bin/python tools/bq_dry_run.py --workshop open-knowledge-format

# 3. Run the verified reference solution
cd workshops/open-knowledge-format
uv run python 05_knowledge_catalog_integration_and_sync/05.3_lookup_context_glossaries_and_entry_links/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `resolve_schema_join_winner(candidates)` — rank candidate `schema-join` links using `SCHEMA_JOIN_PRECEDENCE` (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`) and raise `ValueError` on self-links (`source == target`) or unknown sources.
2. `audit_agent_iam_roles(granted_roles, *, access_target)` — detect both Break-It traps: flag `roles/viewer` (`entryGroups.export` exposure) on restricted Path A groups, and require **both** `roles/dataplex.contentUser` and `roles/dataplex.catalogViewer` for Context Set `EntryLink` reads.
3. `guard_sql_against_allowed_projects(sql, allowed_projects)` — run `canonicalize_googlesql(sql)`, extract all table FQNs via `extract_sql_table_fqns(sql)`, and validate every FQN through `check_fqn_allowed(fqn, allowed_projects)`.

Compare your solution against [`solution.py`](./solution.py).

## 💥 Break-It & Failure Traps

| Trap | Broken Pattern | Failure / Vulnerability | Safe Pattern |
| :--- | :--- | :--- | :--- |
| **`lookupContext` > 10 Entries** | Passing all 25 hits from `searchEntries` into one `lookupContext` call | `ValueError` / RPC `400 INVALID_ARGUMENT` | Rank and slice top `<= 10` candidates before calling `lookup_entry_context()` |
| **`roles/viewer` on Sensitive `EntryGroup`** | Mixing confidential and public concepts in one `EntryGroup` with project `roles/viewer` | Exposes `dataplex.entryGroups.export` across every entry in the group | Isolate confidentiality tiers into separate `EntryGroup`s |
| **Missing `catalogViewer` on Context Set Agent** | Granting only `roles/dataplex.contentUser` to an analyst agent | `403 PERMISSION_DENIED` on `dataplex.entryLinks.get` (`schema-join` / `definition`) | Pair `roles/dataplex.contentUser` + `roles/dataplex.catalogViewer` |
| **Immediate `@bigquery` Attachment** | Calling `lookup_entry` right after `CREATE TABLE` with uppercase `US` | `404 NotFound` from async registration lag or location-case mismatch | Use lowercase `cfg.dataplex_entry_location` (`us`) + `wait_for_bigquery_entry()` |
| **Backticked `INFORMATION_SCHEMA` / Cross-Project FQN** | `` SELECT * FROM `secret-prod.okf_workshop.orders` `` | Data exfiltration or unauthorized catalog enumeration | Enforce `canonicalize_googlesql()` + `extract_sql_table_fqns()` + `check_fqn_allowed()` |

## Key Takeaways

- Always narrow context via the **retrieval triad**: `searchEntries` (`500` keyword / `100` semantic) -> `lookupContext` (`<= 10` resources) -> `entries.get(view=ALL)`.
- Respect platform limits for Business Glossaries (`5,000`/`200`/`3`), `schema-join` (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`), and Data Products (`1,000`/`10`/`50`/`3`).
- Isolate sensitive concepts by `EntryGroup`, pair `contentUser` + `catalogViewer` for Context Set links, retry async `@bigquery` lag in lowercase `us`, and enforce fail-closed `INFORMATION_SCHEMA` and 3-part FQN checks on every SQL query.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Search & `lookupContext` | [About Search](https://docs.cloud.google.com/knowledge-catalog/docs/about-search) · [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) · [REST `lookupContext`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations/lookupContext) |
| Glossaries, `EntryLink`s & Data Products | [Manage Glossaries](https://docs.cloud.google.com/knowledge-catalog/docs/manage-glossaries) · [Manage Entry Links](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-links) · [Data Products Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) |
| IAM & Fully Qualified Names | [IAM & Access Control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) · [IAM Roles](https://docs.cloud.google.com/knowledge-catalog/docs/iam-roles) · [Fully Qualified Names](https://docs.cloud.google.com/knowledge-catalog/docs/fully-qualified-names) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
