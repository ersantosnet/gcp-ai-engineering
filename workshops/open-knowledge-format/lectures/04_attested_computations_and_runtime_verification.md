# Lecture 04 — Attested Computations & Deterministic Runtime Verification

**Module:** [04 — Attested Computations & Runtime Verification](../04_attested_computations_and_runtime_verification/README.md) · **Companion Labs:** `04.1`–`04.4` · **ADR:** [ADR-04](../architectures/04_adr_deterministic_sql_attestation.md) · **Cheatsheet:** [03 — `Attested Computation` & `sql_equality`](../cheatsheets/03_attested_computation_and_sql_equality.md) · **Estimated Study Time:** 60 minutes

Reading a `human-reviewed` metric definition does not guarantee that the number an AI assistant reports came from running that definition. An LLM can summarize `gross-margin.md` flawlessly and still drop a `LEFT JOIN` when generating SQL, swap a staging table, inject an unapproved `WHERE` filter, or hallucinate a rounded display figure. OKF v0.3 closes this gap through its fifth first-class property — **Attestation** — embodied in the sole normative type **`type: Attested Computation`**. This chapter details contract design, safe parameterized BigQuery execution, our `O(n)` finite-state GoogleSQL tokenizer, authoritative job re-reads, and six adversarial Break-It attacks defeated fail-closed.

## Learning Objectives

After studying this chapter and completing Lessons `04.1` through `04.4`, you will be able to:

1. Author a conformant `type: Attested Computation` contract (`runtime`, typed `parameters`, inline `## Computation` or external path, `executor`, `attester`) and enforce inspect-only handling for non-BigQuery runtimes (`python`, `postgres`, `dbt`, `looker`).
2. Execute BigQuery computations safely using typed named `@param` bindings (zero string interpolation), strict identifier regex allowlists, `use_legacy_sql=False`, `okf_concept` job labels, `maximum_bytes_billed >= 50 MiB`, and ephemeral git-ignored receipts.
3. Implement a linear-time `O(n)` finite-state GoogleSQL tokenizer (`<= 64 KB`, zero backtracking regexes) that canonicalizes SQL, blocks comment/semicolon smuggling, forbids DML/DDL, and blocks bare or backticked `INFORMATION_SCHEMA` references.
4. Verify provenance and fidelity deterministically via `attest_sql_equality()` by re-reading the authoritative BigQuery `job_id`, defeating six adversarial Break-It attacks fail-closed.

## First-Principles Mental Model

OKF v0.3 enforces a hard separation between two fundamentally different assurances:

| Assurance Layer | Where Recorded | Cadence | Question Answered |
| :--- | :--- | :--- | :--- |
| **Definition Verification (`verified[]`)** | Inside the Git OKF bundle | Slow (days / quarters) | *Did a qualified reviewer confirm this metric definition and SQL template?* |
| **Execution Attestation (`Attested Computation`)** | Ephemeral runtime receipt (`receipts/`, never committed) | Per query run (milliseconds) | *Did the exact number shown to the user come from running that sanctioned SQL with the stated parameters on the authorized project?* |

```mermaid
flowchart LR
    C["Attested Computation Contract (gross-margin-period.md)"] --> P["Agent Supplies ONLY Typed Parameters (@start_date, @end_date)"]
    P --> E["Executor (run-on-bq): BigQuery Named @param + 50 MiB Cap"]
    E --> R["Ephemeral Receipt (job_id, parameters, claimed result)"]
    R --> A["Deterministic Attester (sql_equality): Re-Read bq_client.get_job(job_id)"]
    C -->|"Canonical Contract SQL"| A
    A -->|"ok == True"| SHOW["Display Value + Verdict + Receipt ID (+ stale_warning if stale)"]
    A -->|"ok == False (Fail Closed)"| SUPPRESS["Suppress Unattested Value + Show Diagnostic Reason"]
```

Notice the critical boundary: **the agent is strictly prohibited from editing or synthesizing the computation SQL**. Its sole responsibility is binding caller values to the declared typed `parameters` holes.

## Designing `Attested Computation` Contracts (`04.1`)

Every `Attested Computation` concept carries up to five contract fields:

- **`runtime` (Required, `E220` if missing):** Execution environment (`bigquery`, `postgres`, `dbt`, `python`, `looker`) defining parameter binding syntax.
- **`parameters` (Optional):** List of typed holes `{ name, type, required }` where `name` and `type` are required (`string`, `integer`, `number`, `boolean`, `date`, `timestamp`) and `required` defaults to `false`.
- **`computation` (Optional):** File path (resolved through `resolve_okf_link()`) pointing to an external SQL/code asset. When omitted, `extract_computation_block()` extracts the first fenced code block immediately beneath a `## Computation` heading in the body.
- **`executor` (Optional):** `{ resource, receipt }` referencing run instructions (such as `../skills/run-on-bq.md`) and listing required receipt fields (`[job_id, executed_sql, result]`).
- **`attester` (Optional):** `{ resource }` pointing to deterministic consumer-side verification code (zero LLM calls!) such as `../attesters/sql_equality.py`.

Consumers **must not** display any value as attested if `runtime`, `attester`, or the computation code is missing (`I206`).

### Execution-Permitted vs. Inspect-Only Runtimes

To prevent arbitrary code execution from untrusted bundles (`CWE-94`), `okf_lab/attestation.py` enforces an explicit runtime allowlist:

- **`EXECUTION_PERMITTED_RUNTIMES = frozenset({"bigquery"})`**
- **`INSPECT_ONLY_RUNTIMES = frozenset({"python", "postgres", "dbt", "looker"})`**

Calling `execute_attested_bq()` on a `runtime: python` concept raises `AttestationError` immediately; learners inspect Python contract declarations statically without ever running `exec()` or `eval()`.

## Safe Parameterized BigQuery Execution (`04.2`)

The `run-on-bq` executor contract (`okf_lab/attestation.py`) enforces five defense-in-depth rules before opening a BigQuery job slot:

1. **Zero String Interpolation:** Caller arguments bind exclusively through BigQuery `ScalarQueryParameter` named `@param` objects constructed by `build_bq_query_job_config()`. Attempting to inject SQL into `@start_date` is treated strictly as a typed `DATE` scalar value by BigQuery.
2. **Strict Identifier Allowlists:** Dynamic project/dataset/table identifiers (where used in configuration or FQN checks) must match `BQ_PROJECT_RE` (`^[a-z][a-z0-9-]{4,28}[a-z0-9]$`) and `BQ_IDENTIFIER_RE` (`^[A-Za-z_][A-Za-z0-9_]{0,127}$`).
3. **Standard GoogleSQL & Attribution:** Every job sets `use_legacy_sql = False` and attaches FinOps label `{"okf_concept": "<slug>"}`.
4. **Minimum Cost Cap (`50 MiB` floor / `100 MiB` default):** BigQuery bills a minimum of `10 MiB` per referenced table. Because Acme Retail's `gross-margin-period.md` references `6` physical tables (`okf_workshop.orders`, `okf_workshop.order_lines`, `okf_workshop.products`, `okf_workshop.fulfillment_costs`, `okf_workshop.shipping_costs`, and `okf_workshop.payment_fees`, totaling `60 MiB` minimum billed bytes), `build_bq_query_job_config()` enforces a `MIN_BYTES_BILLED = 52_428_800` (`50 MiB`) floor and defaults to `DEFAULT_MAX_BYTES_BILLED = 104_857_600` (`100 MiB`).
5. **Ephemeral Receipts:** Receipts (`job_id`, `project_id`, `executed_sql`, `parameters`, `result`, `bytes_billed`, `dry_run`) live transiently in memory or git-ignored `receipts/` — never inside the versioned OKF bundle.

### Acme Retail's 4-Component COGS Contract (`gross-margin-period.md`)

A recurring real-world bug occurs when an analyst computes gross margin using only product unit cost — or joins un-aggregated order-line and fee tables directly, causing multiplicative row fan-out. Acme Retail's canonical SQL contract (`data/bundles/acme_retail_v03/computations/gross-margin-period.md`) pre-aggregates each cost component per `order_id` in its own CTE before joining all **four** COGS components:

```sql
WITH completed_orders AS (
  SELECT
    o.order_id,
    o.net_revenue
  FROM okf_workshop.orders AS o
  WHERE o.order_status = 'COMPLETED'
    AND o.order_date BETWEEN @start_date AND @end_date
),
product_cogs AS (
  SELECT
    ol.order_id,
    SUM(ol.quantity * p.cost) AS product_cost
  FROM okf_workshop.order_lines AS ol
  JOIN okf_workshop.products AS p
    ON ol.product_id = p.product_id
  GROUP BY ol.order_id
),
fulfillment_cogs AS (
  SELECT
    fc.order_id,
    SUM(fc.allocated_cost) AS fulfillment_cost
  FROM okf_workshop.fulfillment_costs AS fc
  GROUP BY fc.order_id
),
shipping_cogs AS (
  SELECT
    sc.order_id,
    SUM(sc.shipping_cost) AS shipping_cost
  FROM okf_workshop.shipping_costs AS sc
  GROUP BY sc.order_id
),
payment_cogs AS (
  SELECT
    pf.order_id,
    SUM(pf.fee_amount) AS payment_fee
  FROM okf_workshop.payment_fees AS pf
  GROUP BY pf.order_id
)
SELECT
  ROUND(SUM(co.net_revenue), 2) AS revenue,
  ROUND(SUM(pc.product_cost), 2) AS product_cost,
  ROUND(COALESCE(SUM(fc.fulfillment_cost), 0), 2) AS fulfillment_cost,
  ROUND(COALESCE(SUM(sc.shipping_cost), 0), 2) AS shipping_cost,
  ROUND(COALESCE(SUM(pf.payment_fee), 0), 2) AS payment_fee,
  ROUND(
    SUM(co.net_revenue)
    - SUM(pc.product_cost)
    - COALESCE(SUM(fc.fulfillment_cost), 0)
    - COALESCE(SUM(sc.shipping_cost), 0)
    - COALESCE(SUM(pf.payment_fee), 0),
    2
  ) AS gross_margin,
  ROUND(
    SAFE_DIVIDE(
      SUM(co.net_revenue)
      - SUM(pc.product_cost)
      - COALESCE(SUM(fc.fulfillment_cost), 0)
      - COALESCE(SUM(sc.shipping_cost), 0)
      - COALESCE(SUM(pf.payment_fee), 0),
      SUM(co.net_revenue)
    ),
    4
  ) AS gross_margin_pct
FROM completed_orders AS co
JOIN product_cogs AS pc
  ON co.order_id = pc.order_id
LEFT JOIN fulfillment_cogs AS fc
  ON co.order_id = fc.order_id
LEFT JOIN shipping_cogs AS sc
  ON co.order_id = sc.order_id
LEFT JOIN payment_cogs AS pf
  ON co.order_id = pf.order_id
```

Notice the exact join semantics: `product_cogs` (`okf_workshop.order_lines` inner-joined with `okf_workshop.products`) uses an **inner `JOIN`**, while `fulfillment_cogs` (`okf_workshop.fulfillment_costs`), `shipping_cogs` (`okf_workshop.shipping_costs`), and `payment_cogs` (`okf_workshop.payment_fees`) use **`LEFT JOIN`s** so orders without optional fee rows are preserved while still deducting every recorded cost — and pre-aggregating each CTE by `order_id` prevents join fan-out. Dropping any of those three `LEFT JOIN`s silently inflates gross margin and fails deterministic attestation immediately.

## Linear-Time `O(n)` GoogleSQL Tokenizer & Deterministic `sql_equality` (`04.3`)

Why write a custom finite-state tokenizer instead of comparing strings with `re.sub()`?

- Backtracking regular expressions for block comments or escaped triple-quoted strings suffer catastrophic exponential slowdown (**ReDoS**, `CWE-1333`) on crafted `100 KB` payloads.
- Naive whitespace removal merges adjacent tokens (`SELECT/**/1` -> `SELECT1`) or strips `#` / `--` inside valid string literals (`'order#123'`).

`tokenize_googlesql(sql)` in `okf_lab/attestation.py` scans character-by-character in strictly **`O(n)`** time after enforcing `len(sql.encode("utf-8")) <= MAX_SQL_BYTES` (`65_536` bytes = `64 KB`):

1. Strips `#` line comments, `--` line comments (supporting both `\r` and `\n` terminators), and `/* ... */` block comments while preserving token boundaries (raising `SqlGuardError` on unclosed block comments).
2. Tokenizes single-quoted, double-quoted, triple-quoted (`'''`, `"""`), and backticked identifiers with backslash `\` escapes (raising `SqlGuardError` on unclosed literals).
3. Recognizes `@param` named parameters cleanly as `kind="param"`.
4. Rejects multi-statement smuggling whenever any non-whitespace token appears after `;`.

`canonicalize_googlesql(sql)` then uppercases unquoted `word` tokens (preserving case inside strings and `@param` values), drops an optional single trailing `;`, and enforces three security invariants:

- First token must belong to `ALLOWED_START_TOKENS = {"SELECT", "WITH"}`.
- Zero tokens may match `FORBIDDEN_SQL_KEYWORDS` (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `TRUNCATE`, `MERGE`, `CREATE`, `ALTER`, `GRANT`, `REVOKE`, `CALL`, `EXECUTE`, `EXPORT`, `LOAD`, `EXTERNAL_QUERY`).
- Zero dot-split segments of **either** unquoted `word` tokens **or** backticked `ident` tokens may equal `INFORMATION_SCHEMA` (case-insensitive), blocking bypasses such as `` `my-proj.okf_workshop.INFORMATION_SCHEMA.TABLES` ``.

### Authoritative Job Re-Read (`attest_sql_equality`)

A compromised agent can lie inside `receipt["executed_sql"]` or alter the final number shown to the user. `attest_sql_equality()` therefore treats the receipt only as a **pointer (`job_id`)** and verifies everything against BigQuery's authoritative job metadata:

```python
verdict = attest_sql_equality(
    doc=margin_doc,
    bundle_root=bundle_root,
    receipt=receipt,
    bq_client=bq_client,
    expected_project=cfg.project_id,
)
if not verdict.ok:
    # Fail closed: suppress unattested number and surface verdict.reason
    raise RuntimeError(f"Attestation blocked: {verdict.reason}")
```

Every check must pass:
1. `job = bq_client.get_job(receipt["job_id"])` succeeds without exception.
2. `job.state == "DONE"`, `job.project == expected_project`, and `job.use_legacy_sql is False`.
3. `canonicalize_googlesql(job.query) == canonicalize_googlesql(contract_sql)`.
4. Authoritative `job.query_parameters` match claimed `receipt["parameters"]`.
5. Authoritative `list(job.result())` rows match claimed `receipt["result"]`.
6. If `is_stale(doc.frontmatter)` is `True`, `verdict.stale_warning` is populated so the caller alerts the user even when `verdict.ok` is `True`.

## Six Adversarial Break-It Attacks Defeated Fail-Closed (`04.4`)

| # | Attack Vector | Mechanism | Deterministic Defense |
| :---: | :--- | :--- | :--- |
| `1` | **Dropped COGS `LEFT JOIN`** | Agent omits `LEFT JOIN shipping_cogs` (`okf_workshop.shipping_costs`) to simplify SQL | Canonical token tuple mismatch -> `ok=False` |
| `2` | **Staging Table Swap** | Agent substitutes `okf_workshop.orders_staging` for `okf_workshop.orders` | Canonical token tuple mismatch -> `ok=False` |
| `3` | **Unauthorized `WHERE` Filter** | Agent adds `AND o.region = 'NA'` to `completed_orders` not present in contract | Canonical token tuple mismatch -> `ok=False` |
| `4` | **Spoofed Display Figure** | Legitimate BigQuery job runs, but agent prints `gross_margin_pct: 0.49` instead of authoritative `0.38` | `list(job.result()) != receipt["result"]` -> `ok=False` |
| `5` | **Comment / Quote / `;` Smuggling** | Attacker embeds `--\rDROP TABLE`, `/* */`, `'''`, or `; SELECT 1` | Finite-state scanner strips `\r` comments & rejects multi-statement `;` and DML (`SqlGuardError`) |
| `6` | **`100 KB` ReDoS Payload & Stale Overlay** | `100 KB` repeated comment/quote pattern + expired `stale_after` | `MAX_SQL_BYTES = 65_536` rejects `100 KB` in `O(1)` before scanning; stale contracts attach `stale_warning` |

## Self-Check Review Questions

1. **Why must `attest_sql_equality()` re-read `bq_client.get_job(job_id)` instead of hashing `receipt["executed_sql"]`?**
   <details><summary>Answer</summary>An agent or compromised tool controls the receipt dictionary it hands back. Only BigQuery's control plane knows the immutable SQL, bound parameters, billing project, completion state, and result rows actually executed for `job_id`.</details>
2. **Why does `canonicalize_googlesql()` inspect dot-split segments of backticked `ident` tokens in addition to bare `word` tokens?**
   <details><summary>Answer</summary>In GoogleSQL, a single backticked identifier can wrap an entire 3-part or 4-part table path such as `` `proj.ds.INFORMATION_SCHEMA.TABLES` ``. Inspecting only bare keywords would let backticked `INFORMATION_SCHEMA` probing slip past Layer 1.</details>
3. **Is exact canonical token equality equivalent to algebraic SQL equivalence?**
   <details><summary>Answer</summary>No — and that is intentional. OKF v0.3 prohibits agents from modifying sanctioned computation SQL, so rejecting algebraic rewrites (reordered joins or rewritten CTEs) prevents subtle semantic drift without requiring a theorem prover.</details>

## Official References

- [OKF v0.3 Specification — Attested Computations (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md)
- [Upstream Attested Computations Guide (`skills/okf-generate/references/attested-computations.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md)
- [Acme Retail `gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md)
- [Acme Retail `run-on-bq.md` Executor Skill](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/skills/run-on-bq.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
