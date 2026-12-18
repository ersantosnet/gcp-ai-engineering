# 04.2 — Safe BigQuery Parameterized Execution

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · **Module Hub:** [Module 04 — Attested Computations & Runtime Verification](../README.md) · **Lecture:** [Lecture 04](../../lectures/04_attested_computations_and_runtime_verification.md)

Executing a verified SQL contract safely requires more than passing a string to `bigquery.Client.query()`. If an agent interpolates dates with Python f-strings (`WHERE order_date BETWEEN '{start}' AND '{end}'`), accepts unvalidated dataset names, leaves legacy SQL enabled, omits billing caps, or commits query receipts back into the OKF Git bundle, a single malformed prompt can cause SQL injection, runaway table scans, or repository pollution.

This lesson implements the **`run-on-bq`** BigQuery executor contract (`okf_lab/attestation.py`) over [`demo.sql`](./demo.sql): strict BigQuery named `@param` bindings (`@start_date`, `@end_date`, `@fiscal_year`), allowlist identifier regexes, `use_legacy_sql=False`, FinOps `okf_concept` labels, the `50 MiB` (`52_428_800` bytes) billing floor, and ephemeral git-ignored receipts.

## 🧠 Intuition First

Why does BigQuery's `ScalarQueryParameter` eliminate SQL injection while keeping execution vectorized and cache-friendly?

1. **Structural Separation of Code and Data:** BigQuery parses the SQL syntax tree once with typed parameter placeholders (`@start_date`, `@end_date`) and binds parameter values separately in the job payload. Even a hostile string like `2026-01-01' OR 1=1 --` fails ISO `DATE` coercion inside `build_bq_query_job_config()` before any RPC leaves the client.
2. **Why `MIN_BYTES_BILLED = 52_428_800` (`50 MiB`) Instead of `1 MiB`?** BigQuery on-demand billing charges a minimum of `10 MiB` (`10_485_760` bytes) **per referenced table**. Acme Retail's 4-component COGS computation in [`demo.sql`](./demo.sql) joins six physical tables (`orders`, `order_lines`, `products`, `fulfillment_costs`, `shipping_costs`, `payment_fees` — spanning four logical COGS sources). Setting a `10 MiB` cap would fail valid queries, while leaving `maximum_bytes_billed` unset risks unbounded scans. Enforcing a `50 MiB` floor (`100 MiB` default) caps worst-case scan cost to fractions of a cent while letting certified multi-table joins execute cleanly.
3. **Ephemeral Receipts Stay Out of Git:** Execution receipts (`job_id`, `parameters`, `result`, `bytes_billed`) describe a single point-in-time query run. Storing them inside `data/bundles/` pollutes Git history and mixes slow-moving knowledge definitions with volatile query output.

At BigQuery's on-demand list price of `` `$6.25` `` per TiB ($1024^4$ bytes), the maximum cost exposure of a guarded query is bounded strictly by:

$$C_{\max} = \frac{B_{\max}}{1024^4} \times 6.25$$

```python
from okf_lab.config import DEFAULT_MAX_BYTES_BILLED, MIN_BYTES_BILLED
from okf_lab.pricing import estimate_bq_scan_cost_usd

cost_floor_usd = estimate_bq_scan_cost_usd(MIN_BYTES_BILLED)        # ~$0.000298 (50 MiB)
cost_default_usd = estimate_bq_scan_cost_usd(DEFAULT_MAX_BYTES_BILLED)  # ~$0.000596 (100 MiB)
```

## Parameterized `run-on-bq` Execution Flow

```mermaid
flowchart LR
    CALL["Caller Inputs (start_date, end_date)"] --> CFG["build_bq_query_job_config (Type Coercion + >= 50 MiB Floor + okf_concept Label)"]
    DOC["gross-margin-period.md + demo.sql"] --> CAN["canonicalize_googlesql (Read-Only SELECT/WITH + Zero INFORMATION_SCHEMA)"]
    CFG --> EXEC["execute_attested_bq (use_legacy_sql=False + Named @param)"]
    CAN --> EXEC
    EXEC -->|"--dry-run (Default)"| TMP["Ephemeral Receipt in TemporaryDirectory (0 B Billed)"]
    EXEC -->|"Live BigQuery"| BQ["BigQuery Job (okf_workshop, Capped Bytes Billed)"]
    BQ --> REC["Ephemeral Receipt -> Pass to Lesson 04.3 Attester"]
```

### `run-on-bq` Execution Guardrails

| Guardrail | Enforced Rule | Helper / Constant in `okf_lab/attestation.py` |
| :--- | :--- | :--- |
| **Named parameters only** | Rejects undeclared keys, missing required keys, and invalid `DATE`/`INT64`/`BOOL` types | `build_bq_query_job_config()` |
| **Project identifier regex** | `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` | `validate_bq_identifier(..., kind="project")` |
| **Dataset / table / column regex** | `^[A-Za-z_][A-Za-z0-9_]{0,127}$` | `validate_bq_identifier(..., kind="table")` |
| **Cross-project & metadata guard** | Blocks `INFORMATION_SCHEMA` and unapproved 3-part FQNs | `check_fqn_allowed(fqn, allowed_projects)` |
| **Standard SQL & billing cap** | `use_legacy_sql=False`, `maximum_bytes_billed >= 52_428_800`, label `okf_concept` | `MIN_BYTES_BILLED`, `execute_attested_bq()` |

## Hands-On Walkthrough

Inspect [`demo.sql`](./demo.sql): Statement 1 implements Acme Retail's certified **4-component COGS** query (`product_cost` via inner `JOIN`, `fulfillment_cost`, `shipping_cost`, and `payment_fee` via `LEFT JOIN`s) bound strictly to `@start_date` and `@end_date`, and matches `data/bundles/acme_retail_v03/computations/gross-margin-period.md` token-for-token. Statement 2 implements the certified Year-to-Date Net Revenue query bound to `@fiscal_year`.

Running [`demo.py`](./demo.py) with `--dry-run`:
1. Verifies exact canonical token equality between [`demo.sql`](./demo.sql) Statement 1 and `gross-margin-period.md`.
2. Builds a guarded `QueryJobConfig` payload via `build_bq_query_job_config()` and runs `execute_attested_bq(..., dry_run=True)`.
3. Serializes the ephemeral dry-run receipt strictly inside `tempfile.TemporaryDirectory()` (leaving zero `receipts/` files behind in the repo).
4. Exercises four negative security assertions: SQL injection string in `@start_date`, undeclared parameter, sub-`50 MiB` byte cap, and cross-project FQN / `INFORMATION_SCHEMA` probing.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "04.2_safe_bigquery_parameterized_execution",
  "demo_sql_matches_contract_tokens": true,
  "job_config": {
    "use_legacy_sql": false,
    "maximum_bytes_billed": 104857600,
    "labels": {"okf_concept": "computations-gross-margin-period"}
  },
  "ephemeral_receipt_bytes": 1680,
  "guardrail_rejections": {
    "sqli_date_rejected": true,
    "undeclared_param_rejected": true,
    "sub_50mib_cap_rejected": true,
    "cross_project_fqn_rejected": true
  }
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 04.2 parameterized execution and guardrail audit offline
uv run python 04_attested_computations_and_runtime_verification/04.2_safe_bigquery_parameterized_execution/demo.py --dry-run

# 2. Validate demo.sql offline via the repository BigQuery dry-run checker
cd ../.. && tools/.venv/bin/python tools/bq_dry_run.py --workshop open-knowledge-format

# 3. Run the reference solution
cd workshops/open-knowledge-format
uv run python 04_attested_computations_and_runtime_verification/04.2_safe_bigquery_parameterized_execution/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `prepare_guarded_margin_job(start_date, end_date, *, max_bytes_billed=DEFAULT_MAX_BYTES_BILLED)` — load `computations/gross-margin-period.md`, validate parameters via `build_bq_query_job_config()`, and verify `use_legacy_sql is False` and `maximum_bytes_billed >= MIN_BYTES_BILLED`.
2. `audit_fqn_boundaries(candidate_fqns, allowed_projects)` — test each FQN with `check_fqn_allowed()` and partition into `{"allowed": [...], "blocked": [...]}`.
3. `execute_and_archive_ephemeral_receipt(start_date, end_date, cfg)` — run `execute_attested_bq(..., dry_run=True)`, write the receipt JSON strictly inside `tempfile.TemporaryDirectory()`, verify the JSON round-trips cleanly, and return the parsed receipt dict with zero files left on disk.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Parameterized Execution Traps

| Attack / Misuse | Trigger in Lab | Enforced Defense | Why It Matters |
| :--- | :--- | :--- | :--- |
| **SQL injection in `@start_date`** | Pass `"2026-01-01' OR 1=1 --"` | `AttestationError` (ISO `DATE` coercion fails) | Stops injection before any BigQuery RPC is built |
| **Undeclared parameter injection** | Pass `{"start_date": ..., "end_date": ..., "extra": "1"}` | `AttestationError` (`Undeclared parameter(s)`) | Prevents callers smuggling unexpected bindings |
| **Sub-floor billing cap** | Pass `max_bytes_billed=10_485_760` (`10 MiB`) | `AttestationError` (`< 52_428_800` floor) | Prevents guaranteed failure on 4+ table COGS joins |
| **Unauthorized cross-project FQN** | `other-proj.secrets.payroll` | `SqlGuardError` (`outside allowed projects`) | Prevents lateral data exfiltration across GCP projects |
| **`INFORMATION_SCHEMA` probe** | `okf_workshop.INFORMATION_SCHEMA.TABLES` | `SqlGuardError` (`INFORMATION_SCHEMA access is forbidden`) | Blocks metadata reconnaissance via SQL tools |

## Key Takeaways

- Never interpolate runtime arguments into OKF computation SQL — bind every input through typed BigQuery `ScalarQueryParameter` entries (`@start_date`, `@end_date`, `@fiscal_year`).
- Pair `use_legacy_sql=False`, `okf_concept` job labels, and `maximum_bytes_billed >= 50 MiB` on every BigQuery execution for predictable FinOps governance.
- Keep execution receipts strictly ephemeral (in memory, `tempfile.TemporaryDirectory()`, or git-ignored `receipts/`), never inside versioned OKF bundle folders.

## Production BigQuery Executor Checklist

1. **Bind Parameters Through `QueryJobConfig` Only:** Construct `bigquery.ScalarQueryParameter(name, bq_type, coerced_value)` entries via `build_bq_query_job_config()`; forbid string formatting on SQL templates.
2. **Enforce `MIN_BYTES_BILLED` Floor (`50 MiB`):** Reject caps below `52_428_800` bytes so multi-table COGS queries never fail deterministically on BigQuery's `10 MiB`-per-table minimum while still bounding runaway scans.
3. **Tag Every Job With `okf_concept`:** Sanitize the concept ID into a valid BigQuery label (`computations-gross-margin-period`) so FinOps dashboards attribute spend per metric.
4. **Restrict Table FQNs Before Execution:** Pass referenced table identifiers through `check_fqn_allowed(..., allowed_projects)` to block `INFORMATION_SCHEMA` probing and unauthorized cross-project reads.
5. **Isolate Receipts From Git:** Verify `.gitignore` matches `receipts/` and `*.receipt.json`, and use `tempfile.TemporaryDirectory()` in tests and dry-runs so zero receipt artifacts remain in the working tree.

## Self-Check Review Questions

1. **Why does `build_bq_query_job_config()` reject `max_bytes_billed = 10_485_760` (`10 MiB`)?**
   <details><summary>Answer</summary>BigQuery bills a minimum of `10 MiB` per referenced table. Because Acme Retail's 4-component COGS query reads multiple physical tables (`orders`, `order_lines`, `products`, `fulfillment_costs`, `shipping_costs`, `payment_fees`), caps below `50 MiB` (`52_428_800` bytes) cause valid queries to fail prematurely.</details>
2. **How does `demo.py` prove `demo.sql` Statement 1 has not drifted from `gross-margin-period.md`?**
   <details><summary>Answer</summary>It runs `canonicalize_googlesql()` on both Statement 1 of `demo.sql` and the extracted `## Computation` block from `gross-margin-period.md` and asserts exact canonical token-tuple equality.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Acme Retail `run-on-bq.md` Executor | [`bundles/acme_retail/skills/run-on-bq.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/skills/run-on-bq.md) |
| Acme Retail `gross-margin-period.md` | [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md) |
| Attested Computations Guide | [`skills/okf-generate/references/attested-computations.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md) |
| OKF v0.3 Specification | [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
