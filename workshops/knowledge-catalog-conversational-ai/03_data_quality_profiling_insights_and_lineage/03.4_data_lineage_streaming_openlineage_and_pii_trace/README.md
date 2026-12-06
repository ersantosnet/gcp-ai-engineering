# Lesson 03.4 — Data Lineage, Streaming, OpenLineage & PII Trace

**Foundations & Go Deeper:** Connect lineage propagation and unintended downstream leakage to statistical leakage concepts in [Relationships, Correlation & Leakage](../../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb).

## 🧠 Intuition First

Blocking `kc_ai_workshop.kc_banking_customers_pii` directly is easy because its name advertises PII. Real incidents happen two hops downstream when a developer creates a staging view such as `kc_ai_workshop.stg_pii_leak_demo` that joins `fintech_acct_balances` with `kc_banking_customers_pii` and renames `email_address` to `contact_email`. A schema-only check on the view sees no `RESTRICTED_PII` tag on `stg_pii_leak_demo` and lets a conversational agent query it.

**Data Lineage (`datalineage.googleapis.com`)** records the execution graph of every transformation using three primitives — **Process** (the job or SQL query definition), **Run** (a specific execution with timestamps and state), and **LineageEvent** (explicit `source -> target` links, including column-level `field` edges classified as `EXACT_COPY` or `OTHER`). Walking upstream from `stg_pii_leak_demo.contact_email` immediately exposes `kc_banking_customers_pii.email_address`, even after column renaming.

```mermaid
flowchart LR
  S1["fintech_acct_balances (acct_id, eod_bal_usd, tier_cd)"] -->|"EXACT_COPY"| P["Process: BigQuery View / ETL Run"]
  S2["kc_banking_customers_pii (email_address) [RESTRICTED_PII]"] -->|"EXACT_COPY (renamed)"| P
  P --> T["stg_pii_leak_demo (contact_email)"]
  T -->|"SearchLineageStreaming (UPSTREAM, <= 100 hops)"| AUDIT["PII Leak Detector"]
  EXT["External Spark / Airflow / dbt"] -->|"OpenLineage v1 (<= 5 MB JSON)"| OL["process_open_lineage_run_event()"]
  OL --> P
  AUDIT --> GATE["Block View at Layer 1 Gate (0 B billed)"]
```

## The Process / Run / Event Data Model

Every lineage edge in `google-cloud-datacatalog-lineage==0.7.1` belongs to a three-level hierarchy scoped to `projects/{project}/locations/{location}`:

1. **Process (`Process`):** Represents a logical data pipeline, BigQuery view definition, Dataflow job, or Spark application (`origin`, `display_name`, `attributes`).
2. **Run (`Run`):** Represents one execution of that `Process` (`start_time`, `end_time`, `state`).
3. **LineageEvent (`LineageEvent`):** Records one or more `EventLink` edges inside a `Run`, each connecting a `source` `EntityReference(fully_qualified_name, field)` to a `target` `EntityReference(fully_qualified_name, field)` with optional `DependencyInfo(dependency_type)`.

### Column-Level `DependencyType`: `EXACT_COPY` vs. `OTHER`

In `datacatalog_lineage_v1.DependencyType`, column-level links distinguish direct copies from transformed expressions:

- **`EXACT_COPY`:** The target column copies raw values directly from the source column (including column renames such as `c.email_address AS contact_email` in `stg_pii_leak_demo`). Direct PII inheritance applies immediately.
- **`OTHER`:** The target column derives from the source via aggregation, hashing, substring extraction, or conditional expressions (for example `COUNT(DISTINCT email_address)` or `SHA256(email_address)`). Risk depends on reversibility and k-anonymity rather than raw-value projection.

## `search_links` vs. `search_lineage_streaming`

Pick the query RPC that matches your graph depth and regional footprint.

| Dimension | `LineageClient.search_links` | `LineageClient.search_lineage_streaming` |
| :--- | :--- | :--- |
| **Traversal Depth** | Single hop (`1` hop per RPC; client loops manually for multi-hop BFS) | Native multi-hop server-side streaming up to **`100` hops** (`SearchLimits.max_depth`) |
| **Direction Control** | Separate `source` or `target` queries | Explicit `SearchDirection.UPSTREAM` or `SearchDirection.DOWNSTREAM` |
| **Multi-Region Support** | Single location per `parent` | Accepts `locations=[...]` for cross-region lineage traversal |
| **Dependency Filtering** | Filter client-side after fetching pages | Server-side `SearchFilters(dependency_types=[EXACT_COPY])` |
| **Retention Window** | **`30-day`** metadata retention | **`30-day`** metadata retention |
| **Best Fit** | Point lookups of immediate parent/child tables | PII blast-radius tracing, root-cause impact analysis, CI lineage gates |

```python
from google.cloud import datacatalog_lineage_v1 as lineage_v1

req = lineage_v1.SearchLineageStreamingRequest(
    parent="projects/your-gcp-project-id/locations/us",
    locations=["us", "us-central1"],
    root_criteria=lineage_v1.SearchLineageStreamingRequest.RootCriteria(
        entities=lineage_v1.MultipleEntityReference(
            entities=[
                lineage_v1.EntityReference(
                    fully_qualified_name=(
                        "bigquery:your-gcp-project-id.kc_ai_workshop.stg_pii_leak_demo"
                    ),
                    field=["contact_email"],
                )
            ]
        )
    ),
    direction=lineage_v1.SearchLineageStreamingRequest.SearchDirection.UPSTREAM,
    filters=lineage_v1.SearchLineageStreamingRequest.SearchFilters(
        dependency_types=[lineage_v1.DependencyType.EXACT_COPY],
    ),
    limits=lineage_v1.SearchLineageStreamingRequest.SearchLimits(
        max_depth=100,
        max_results=500,
    ),
)
```

### Operational Graph-Explosion Check

When walking multi-hop lineage across shared dimension tables with average branching factor $b$ and depth $d \le 100$, worst-case unpruned visits scale as:

$$V(b, d) \approx \sum_{k=1}^{d} b^k$$

In Python, always bound both `max_depth` and `max_results` (and filter `dependency_types=[EXACT_COPY]` for direct PII audits) so shared lookup tables cannot blow up memory or RPC time:

```python
safe_depth = min(requested_depth, 100)
safe_results = min(requested_results, 1000)
```

## Emitting Custom Lineage with OpenLineage v1 (`<= 5 MB` Cap)

BigQuery, Composer, Dataproc, and Dataflow emit lineage automatically when `datalineage.googleapis.com` is enabled. For custom Python pipelines, external dbt runs, or third-party Spark jobs, push standard **OpenLineage v1** `RunEvent` JSON payloads using `LineageClient.process_open_lineage_run_event`:

- **Payload cap:** Each `ProcessOpenLineageRunEventRequest` payload must stay strictly at or below **`5 MB`** (`5 * 1024 * 1024` bytes UTF-8 encoded).
- **Idempotency:** Pass a deterministic UUID in `request_id` so network retries do not create duplicate runs.
- **Column lineage facet:** Attach OpenLineage's `columnLineage` output dataset facet mapping `contact_email` to `kc_banking_customers_pii.email_address` (`DIRECT` / `IDENTITY` -> `EXACT_COPY`) so external pipelines participate in the same PII trace as native BigQuery jobs.

## Compliance & Retention Boundaries (No CMEK)

> [!WARNING]
> **Data Lineage does not support Customer-Managed Encryption Keys (CMEK)** and retains recorded lineage metadata for **30 days**.
> - Never embed raw PII values, SQL string literals containing customer secrets, or credentials inside custom `Process.attributes`, `Run.attributes`, or OpenLineage custom facets.
> - Export snapshots to a CMEK-encrypted BigQuery dataset if your compliance policy requires lineage audit history longer than 30 days.

## Inspecting `stg_pii_leak_demo` Safely (`demo.sql`)

When verifying a suspected PII leak during an incident response, **never run `SELECT *` on the suspect view** — doing so copies raw PII into query logs, notebooks, and terminal scrollback. `demo.sql` inspects `kc_ai_workshop.stg_pii_leak_demo` using only aggregate counts (`COUNT(*)`, `COUNTIF(contact_email IS NOT NULL)`, `COUNT(DISTINCT tier_cd)`), leaving zero raw email values in query results.

## Step-by-Step Walkthrough

```bash
# Offline plan & protobuf validation (checks 5 MB OpenLineage cap, streaming request, column FQN)
uv run python 03_data_quality_profiling_insights_and_lineage/03.4_data_lineage_streaming_openlineage_and_pii_trace/demo.py --print-plan
uv run python 03_data_quality_profiling_insights_and_lineage/03.4_data_lineage_streaming_openlineage_and_pii_trace/demo.py --dry-run

# Live run: queries SearchLinks + SearchLineageStreaming (and safe aggregate demo.sql)
uv run python 03_data_quality_profiling_insights_and_lineage/03.4_data_lineage_streaming_openlineage_and_pii_trace/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 03_data_quality_profiling_insights_and_lineage/03.4_data_lineage_streaming_openlineage_and_pii_trace/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Wrong FQN separator (`bigquery://` instead of `bigquery:`):** Passing a Dataplex URI or dot-only string to `EntityReference.fully_qualified_name` returns empty lineage results with HTTP `200`, making a real PII leak look clean! **Guardrail:** Always use Knowledge Catalog FQN format `bigquery:<project>.<dataset>.<table>` (lowercased prefix).
- **Break-It 2 — Relying on automatic lineage past the `30-day` retention window:** A view created 60 days ago without recent query runs or periodic metadata exports loses ephemeral run links after 30 days. **Guardrail:** Schedule periodic OpenLineage or lineage export snapshots for long-term compliance archives.
- **Break-It 3 — Exceeding the `5 MB` OpenLineage event limit:** Wide dbt manifests or Spark jobs packing thousands of column facets into one `RunEvent` fail with `INVALID_ARGUMENT`. **Guardrail:** Measure `len(json.dumps(event).encode("utf-8")) <= 5 * 1024 * 1024` locally and omit verbose SQL/schema facets before submitting.
- **Break-It 4 — Treating `OTHER` as automatically PII-free:** A `SUBSTR(synthetic_tax_id, 1, 11)` or `LOWER(email_address)` transformation may classify as `OTHER` even though it still exposes PII. **Guardrail:** Auto-block `EXACT_COPY` edges from `RESTRICTED_PII` sources and flag `OTHER` edges for security steward review.
- **Break-It 5 — Querying raw rows while triaging a leak:** Running `SELECT contact_email FROM stg_pii_leak_demo LIMIT 10` inside a shared notebook commits synthetic or real PII into `.ipynb` outputs. **Guardrail:** Restrict triage SQL to counts and metadata (`demo.sql`) and gate notebooks with `kc_ai_lab.sanitizer.sanitize_notebook_file`.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook building single-hop/streaming lineage queries, OpenLineage v1 events, and safe leak counts | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first CLI validating `SearchLinksRequest`, `SearchLineageStreamingRequest`, and `<= 5 MB` OpenLineage payloads | `uv run python demo.py --dry-run` (pass `--emit-openlineage` in live mode to emit & delete a temp process) |
| `demo.sql` | Aggregate-only BigQuery audit counting exposed rows per `tier_cd` with zero raw email projection | Validate via `tools/bq_dry_run.py` or run in BigQuery Studio |
| `exercise.py` | Learner stubs: `classify_upstream_pii_risk` and `check_openlineage_payload_size` | Implement `EXACT_COPY` -> `BLOCK` and `OTHER` -> `REVIEW` |
| `solution.py` | Reference classifier and 5 MB UTF-8 JSON size validator | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and prints:

- `streaming_direction: "UPSTREAM"`, `streaming_max_depth: 100`, `streaming_dependency_types: ["EXACT_COPY"]`.
- `retention_days: 30` and `cmek_supported: false` explicitly surfaced in the audit record.
- `openlineage_within_5mb: true` with exact UTF-8 byte count of the `columnLineage` `RunEvent`.
- `inherited_pii_gate`: `allowed: false`, `stage: "metadata_block"`, `bytes_billed: 0` for `stg_pii_leak_demo`.

### Incident-Response Remediation Steps

When an upstream trace flags an `EXACT_COPY` path from `kc_banking_customers_pii`, follow four steps in order:

1. Block the downstream view immediately at the Layer 1 Metadata Gate (zero query cost).
2. Confirm blast radius with `demo.sql` aggregate counts only—never dump raw PII rows.
3. Replace the unmasked projection with a BigQuery `DataPolicy` masked column or remove `contact_email` from the view.
4. Re-run `search_lineage_streaming` after the updated view refresh to confirm the `EXACT_COPY` edge is gone.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Data lineage architecture & retention | [About data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) |
| Querying & viewing lineage | [Use data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage) |
| Streaming multi-hop lineage API | [Search lineage streaming API](https://docs.cloud.google.com/knowledge-catalog/docs/search-lineage-streaming-api) |
| OpenLineage v1 ingestion (`5 MB` cap) | [Integrate OpenLineage with Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/open-lineage) |
| OpenLineage to Data Lineage mapping | [OpenLineage mapping](https://docs.cloud.google.com/knowledge-catalog/docs/openlineage-mapping) |
| PII leakage tracing workflow | [Track PII leakage with data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-use-cases-pii-leakage) |
| Multi-region lineage overview | [Multi-region lineage overview](https://docs.cloud.google.com/knowledge-catalog/docs/multi-region-lineage-overview) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
