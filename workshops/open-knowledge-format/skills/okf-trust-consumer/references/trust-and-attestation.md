# Trust Tiers, Conflict Precedence & Fail-Closed Attestation

Consumer decision reference for [`okf-trust-consumer`](../SKILL.md). See the official [OKF Specification](https://okf.md/spec) for normative provenance and attestation definitions.

## Actor Schemes & Trust-Tier Derivation

Only **current** `verified[]` entries (where `verified.at >= generated.at`, or `generated.at` is absent) count toward a concept's trust tier. Any entry with `verified.at < generated.at` is **historical** (`I204`) and does not confer trust.

| Actor Identifier Pattern | Classification | Derived Trust Tier (When Current) |
| :--- | :--- | :--- |
| `human:<id>` (e.g. `human:analytics-lead`) | `human` | `human-reviewed` |
| `team:<id>` (e.g. `team:finance-ops`) | `team` | `machine-confirmed` (never `human-reviewed`) |
| `process:<id>` (e.g. `process:nightly-etl`) | `process` | `machine-confirmed` |
| `<producer>/<version>` (e.g. `okf-enricher/0.3`) | `producer` | `machine-confirmed` |
| Missing or historical-only `verified[]` | `none` / `invalid` | `unverified` |

## Four-Level Conflict Precedence

When two or more concepts define overlapping metrics or policies, sort candidates by this strict tuple (highest priority first):

1. **Lifecycle status:** `stable` (`3`) > `draft` (`2`) > `deprecated` (`1`) > `unknown` (`0`).
2. **Derived trust tier:** `human-reviewed` (`3`) > `machine-confirmed` (`2`) > `unverified` (`1`).
3. **Freshness (`stale_after`):** non-stale (`0`) > stale or malformed timestamp (`1`).
4. **Generation recency:** newest valid RFC 3339 `generated.at` timestamp descending.

## Fail-Closed `sql_equality` Attestation Contract

A deterministic attester MUST verify both **provenance** and **fidelity** by re-reading the authoritative job from BigQuery (`bq_client.get_job(job_id)`):

1. **Contract check:** Concept `type` is `Attested Computation`, `runtime` is `bigquery` (`python`/`postgres`/`dbt`/`looker` are inspect-only), `attester` is declared, and the SQL block passes the read-only `O(n)` GoogleSQL guard (`SELECT`/`WITH` only, zero DML/DDL, zero `INFORMATION_SCHEMA` references, zero multi-statement `;`).
2. **Job state & project:** Authoritative `job.state == "DONE"`, `job.project == expected_project`, and `job.use_legacy_sql is False`.
3. **Canonical SQL equality:** `canonicalize_googlesql(job.query)` equals `canonicalize_googlesql(contract_sql)` after stripping comments and normalizing unquoted keyword casing.
4. **Parameter & result fidelity:** Authoritative `job.query_parameters` match claimed receipt parameters, and authoritative `list(job.result())` rows match the claimed result rows (catching spoofed display numbers or dropped `LEFT JOIN` clauses).
5. **Staleness annotation:** If `is_stale(doc.frontmatter)` is true, attach a `stale_warning` even when the SQL job matches.
6. **Fail-closed default:** Any missing field, client error, mismatch, or timeout returns `ok=False` and suppresses the unattested value.

## Three-Layer Defense-in-Depth Safety Stack

1. **Layer 1 — Trust & SQL Gate (`0 B` billed):** Runs in `before_tool_callback` before any BigQuery job is submitted. Blocks `deprecated`/`unknown` concepts, `unverified` concepts (unless explicitly opted in), unattested required metrics, non-read-only SQL, `INFORMATION_SCHEMA` introspection, unauthorized cross-project FQNs, and `maximum_bytes_billed < 52,428,800` (`50 MiB` floor).
2. **Layer 2 — Cloud DLP v2 De-Identification:** Runs first on user prompts and serialized tool outputs (including Pydantic models and dataclasses) so PII is redacted before downstream screening or logging.
3. **Layer 3 — Regional Model Armor REP (`modelarmor.<region>.rep.googleapis.com`):** Runs strictly after Cloud DLP v2. Fails closed on `MATCH_FOUND`, `FAILURE`, `PARTIAL`, missing `sanitization_result`, or RPC/timeout exceptions.

Run [`scripts/scan.py`](../scripts/scan.py) to inspect bundle trust tiers and staleness before executing any analytical tool.

---

*License: Apache-2.0 — Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)).*
