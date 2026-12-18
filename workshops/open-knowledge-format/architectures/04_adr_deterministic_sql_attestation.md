# ADR-04 — Deterministic SQL Attestation & Authoritative Job Re-Read

**Status:** Accepted · **Module:** [`04_attested_computations_and_runtime_verification`](../04_attested_computations_and_runtime_verification/README.md) · **Security Control:** `F-06`

## Context

An agent reading a verified metric definition can still fabricate a number, drop a `LEFT JOIN` from Acme Retail's 4-component COGS query, inject an extra `WHERE` clause, swap a staging table, or spoof the displayed result after running a legitimate query. Using an LLM-as-a-judge to audit SQL equivalence is non-deterministic and vulnerable to prompt injection, while backtracking regular expressions for comment stripping are vulnerable to ReDoS on crafted payloads.

## Decision

1. **Strict Separation of Definition, Execution & Attestation (`okf_lab/attestation.py`):**
   - Implement OKF v0.3's sole normative type (`type: Attested Computation`) with explicit `runtime`, typed `parameters`, inline `## Computation` fenced block (or external path resolved via `resolve_okf_link`), `executor: { resource, receipt }`, and `attester`.
   - Restrict live execution strictly to `EXECUTION_PERMITTED_RUNTIMES = frozenset({"bigquery"})`. Non-BigQuery runtimes (`python`, `postgres`, `dbt`, `looker`) remain inspect-only contract declarations (`execute_attested_bq` raises `AttestationError`).
   - Keep runtime receipts strictly ephemeral (`receipts/`, `*.receipt.json`, git-ignored) and never persist receipts inside the OKF bundle directory.
2. **Parameterized BigQuery Execution Guardrails:**
   - Bind caller inputs strictly through typed BigQuery named `@param` query parameters (zero string interpolation), validate table/dataset/column identifiers via `BQ_IDENTIFIER_RE` and projects via `BQ_PROJECT_RE`, require `use_legacy_sql=False`, attach an `okf_concept` FinOps job label, and enforce a `maximum_bytes_billed >= 52_428_800` (`50 MiB`) floor (defaulting to `104_857_600` = `100 MiB` so all `6` physical tables in `gross-margin-period.md` pass BigQuery's `10 MiB`/table minimum).
3. **Linear-Time `O(n)` Finite-State GoogleSQL Tokenizer (`<= 64 KB`):**
   - Reject SQL inputs exceeding `MAX_SQL_BYTES = 65_536` (`64 KB`).
   - Scan character-by-character with zero backtracking regexes (immune to `100 KB` ReDoS), stripping `#`, `--`, and `/* */` comments while preserving token boundaries, handling `\r` and `\n` line terminators, parsing single/double/triple-quoted (`'''`/`"""`) and backtick literals with backslash escapes, recognizing `@param` tokens, and rejecting unclosed literals/comments or multi-statement `;` smuggling.
   - `canonicalize_googlesql()` enforces read-only `SELECT`/`WITH` entry tokens, blocks `FORBIDDEN_SQL_KEYWORDS` (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `TRUNCATE`, `MERGE`, `CREATE`, `ALTER`, `GRANT`, `REVOKE`, `CALL`, `EXECUTE`, `EXPORT`, `LOAD`, `EXTERNAL_QUERY`), and blocks `INFORMATION_SCHEMA` across both unquoted words and dot-split backticked identifiers (e.g., `` `proj.ds.INFORMATION_SCHEMA.TABLES` ``).
4. **Authoritative Job Re-Read (`attest_sql_equality`):**
   - Never trust `receipt["executed_sql"]` or agent-displayed values. Re-fetch the authoritative job via `bq_client.get_job(receipt["job_id"])`.
   - Require `job.state == "DONE"`, `job.project == expected_project`, `job.use_legacy_sql is False`, exact canonical token equality between `job.query` and the concept's contract SQL, exact match between `job.query_parameters` and claimed `receipt["parameters"]`, and exact row match between `list(job.result())` and `receipt["result"]`.
   - Fail closed (`ok=False`) on any mismatch, missing contract element, or client error, suppressing the unattested value and surfacing the diagnostic `reason`. Attach `stale_warning` if `is_stale()` is true.

## Consequences

- **Positive:** Eliminates SQL injection, comment/semicolon smuggling, ReDoS, dropped-join drift, and display-value spoofing with deterministic sub-millisecond verification.
- **Trade-off:** Canonical token equality rejects semantically equivalent algebraic rewrites (such as reordering `SELECT` columns or rewriting a CTE), which is intentional because OKF v0.3 prohibits agents from editing sanctioned computation SQL.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
