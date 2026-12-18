# Cheatsheet 03 — `Attested Computation`, BigQuery Parameters & `sql_equality`

## Sole Normative OKF v0.3 Type (`type: Attested Computation`)

```yaml
---
type: Attested Computation
title: Gross Margin by Period
runtime: bigquery
parameters:
  - name: start_date
    type: date
    required: true
  - name: end_date
    type: date
    required: true
executor:
  resource: ../skills/run-on-bq.md
  receipt:
    - job_id
    - executed_sql
    - result
attester:
  resource: ../attesters/sql_equality.py
stale_after: "2027-06-30"
---
```

- **Required for attested display:** `runtime`, `attester`, and a computation block (external `computation` file resolved via `resolve_okf_link()` or first fenced code block under `## Computation`). Missing `runtime` is error `E220`; missing `attester` or computation block emits `I206` and **forbids** displaying any output as attested.
- **Runtime execution policy:** Only `bigquery` is executable (`EXECUTION_PERMITTED_RUNTIMES`). `python`, `postgres`, `dbt`, and `looker` are inspect-only contract declarations (`execute_attested_bq` raises `AttestationError`).

## BigQuery Executor Guardrails (`run-on-bq` & `okf_lab/attestation.py`)

| Guardrail | Requirement | Enforced Constant / Regex |
| :--- | :--- | :--- |
| Parameter binding | BigQuery named `@param` only (zero f-string / `%s` interpolation) | `build_bq_query_job_config()` |
| Project identifier | Strict allowlist | `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` |
| Dataset / table / column | Strict allowlist | `^[A-Za-z_][A-Za-z0-9_]{0,127}$` |
| SQL dialect | Standard GoogleSQL only | `use_legacy_sql=False` |
| Cost ceiling | Minimum floor (`50 MiB`; default `100 MiB` covers `6` tables at `10 MiB`/table) | `MIN_BYTES_BILLED = 52_428_800` |
| FinOps attribution | Label attached to every job | `labels={"okf_concept": "<slug>"}` |
| Receipt storage | Ephemeral only, never inside the OKF bundle | Git-ignored `receipts/`, `*.receipt.json` |

## `O(n)` Finite-State GoogleSQL Tokenizer & Canonicalizer (`<= 64 KB`)

| Check | Exact Behavior | Attack Defeated |
| :--- | :--- | :--- |
| Byte length cap | `len(sql.encode("utf-8")) <= 65_536` (`64 KB`) | `100 KB` ReDoS and parser DoS |
| Zero backtracking regexes | Character-by-character finite-state lexer | Catastrophic regex backtracking |
| Comment & newline handling | Strips `#`, `--`, `/* */` across `\n` and `\r`; preserves token boundaries | Comment smuggling (`SELECT/**/1`) |
| Quote & escape support | Single, double, triple (`'''`/`"""`), and backtick identifiers with `\` escapes | String-boundary escape injection |
| Single-statement rule | Rejects any non-whitespace token after `;` | Multi-statement `; DROP TABLE` smuggling |
| Read-only & FQN guards | Must start with `SELECT` or `WITH`; blocks `INSERT`/`UPDATE`/`DELETE`/`DROP`/`TRUNCATE`/`MERGE`/`CREATE`/`ALTER`/`GRANT`/`REVOKE`/`CALL`/`EXECUTE`/`EXPORT`/`LOAD`/`EXTERNAL_QUERY`; blocks `INFORMATION_SCHEMA` across **both** bare words and backticked identifiers | DDL/DML escalation, federated bypass, and schema probing |

## Deterministic `sql_equality` Verification Checklist

1. Re-read authoritative BigQuery job via `bq_client.get_job(receipt["job_id"])` — never trust `receipt["executed_sql"]` or agent prose.
2. Assert `job.state == "DONE"`, `job.project == expected_project`, and `job.use_legacy_sql is False`.
3. Assert `canonicalize_googlesql(job.query) == canonicalize_googlesql(contract_sql)`.
4. Assert `job.query_parameters` match claimed `receipt["parameters"]`.
5. Assert `list(job.result())` rows match `receipt["result"]` (catches spoofed display figures).
6. Fail closed (`ok=False`) on any mismatch or error, suppressing the number and returning `reason`. Attach `stale_warning` when `now >= stale_after`.

## Acme Retail 4-Component COGS Reference Contract

| Component | Pre-Aggregated CTE & Join Type in `gross-margin-period.md` | Failure Mode If Dropped |
| :--- | :---: | :--- |
| `product_cost` (`okf_workshop.order_lines` + `okf_workshop.products`) | `product_cogs` inner `JOIN` | Missing product unit cost (`SUM(ol.quantity * p.cost)`) |
| `fulfillment_cost` (`okf_workshop.fulfillment_costs`) | `fulfillment_cogs` `LEFT JOIN` | Silently inflates gross margin by omitting inbound warehouse allocation |
| `shipping_cost` (`okf_workshop.shipping_costs`) | `shipping_cogs` `LEFT JOIN` | Silently inflates gross margin by omitting outbound carrier freight |
| `payment_fee` (`okf_workshop.payment_fees`) | `payment_cogs` `LEFT JOIN` | Silently inflates gross margin by omitting card processing fees |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
