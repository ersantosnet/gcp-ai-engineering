# TheLook Analytics Agent Service Level Agreement (SLA)

> **Document ID:** `TLK-POL-002` | **Effective:** 2026-01-01 | **Classification:** `INTERNAL` | **Scope:** TheLook AI Analyst Agents on Vertex AI and BigQuery

## 1. BigQuery Cost and Write-Safety Guardrails

Every AI analyst agent querying `bigquery-public-data.thelook_ecommerce` or workshop scratch datasets must enforce strict query governance:

- **Maximum Bytes Billed Cap:** Daily KPI queries must configure `maximum_bytes_billed <= 100 MB` (`100_000_000` bytes). The recommended workshop default is **50 MiB** (`52_428_800` bytes).
- **BigQuery On-Demand Floor:** ADK's `BigQueryToolConfig` enforces a hard minimum of **10 MiB** (`10_485_760` bytes), matching BigQuery's minimum on-demand billing increment per table referenced.
- **Read-Only Execution:** All interactive analyst agents must set `write_mode=WriteMode.BLOCKED` (or use `execute_sql_readonly` on Google Cloud Managed BigQuery MCP). Any `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `DROP`, `CREATE`, or `TRUNCATE` statement must be rejected before execution.
- **Row Cap:** Limit interactive result payloads to at most **20–50 rows** (`max_query_result_rows`) with explicit `LIMIT` clauses so tool responses never overflow the model context window.

## 2. Privacy and PII Protection Rules

- Customer personally identifiable information (PII) columns in `bigquery-public-data.thelook_ecommerce.users`—specifically `email`, `street_address`, `latitude`, and `longitude`—**must never be returned unmasked** in tool outputs, model prompts, session state, or final answers.
- Analysts querying customer segments should project only non-identifying attributes (`country`, `state`, `traffic_source`, `gender`, `age` bucketed into bands) and aggregate counts.
- OpenTelemetry span message content capture must remain disabled by default (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) so prompt and SQL output payloads do not leak into trace backends.

## 3. Latency, Model Tiering, and Loop Guardrails

| Operational Metric | Target / Hard Limit | Enforcement Mechanism |
| :--- | :--- | :--- |
| Interactive analyst response latency | **`p95 < 8.0s`** | Default to `gemini-3.8-flash`; route narrow SQL specialists to `gemini-3.5-flash-lite` |
| Max LLM calls per user invocation | **`<= 12` calls** | `RunConfig(max_llm_calls=12)` on every `Runner.run_async()` call |
| BigQuery scanned bytes per query | **`10 MiB <= bytes <= 100 MB`** | `QueryJobConfig(maximum_bytes_billed=...)` and `BigQueryToolConfig` |
| SQL write permissions | **Blocked (`0` mutations)** | `WriteMode.BLOCKED` and least-privilege IAM `roles/bigquery.jobUser` |

## 4. Incident Escalation

- If a query is blocked by `maximum_bytes_billed`, narrow the projection (avoid `SELECT *` and unconstrained `CROSS JOIN`), filter on `status` or `created_at`, and re-run a dry-run byte estimate before raising the cap.
- If a tool call fails due to missing permissions or disabled APIs, report the exact error cleanly instead of inventing placeholder figures.
