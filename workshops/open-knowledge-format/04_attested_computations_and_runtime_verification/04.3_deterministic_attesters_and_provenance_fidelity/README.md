# 04.3 — Deterministic Attesters & Provenance Fidelity

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Numerics & Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · **Module Hub:** [Module 04 — Attested Computations & Runtime Verification](../README.md) · **Lecture:** [Lecture 04](../../lectures/04_attested_computations_and_runtime_verification.md)

Running a parameterized query is only half of attestation. If an agent reports a number alongside a self-authored receipt dictionary (`{"executed_sql": "...", "result": [{"gross_margin_pct": 0.4466}]}`), how does the consumer verify that BigQuery actually ran the exact sanctioned query on the right project and produced that exact figure? Asking a second LLM to "review whether two SQL strings look equivalent" is slow, non-deterministic, and vulnerable to prompt injection.

This lesson implements OKF v0.3's **deterministic, non-LLM `sql_equality` attester** (`okf_lab/attestation.py`): a strictly linear-time `O(n)` finite-state GoogleSQL tokenizer (`<= 64 KB`), a read-only canonicalizer blocking bare and backticked `INFORMATION_SCHEMA` references, and an authoritative BigQuery `get_job(job_id)` re-read that checks **provenance** (SQL, parameters, project, state, dialect) and **fidelity** (exact result rows) fail-closed.

## 🧠 Intuition First

Think of deterministic attestation like verifying a bank wire transfer by checking the bank ledger directly using the confirmation ID, rather than trusting a screenshot pasted into chat:

1. **Provenance Verification:** `attest_sql_equality()` ignores the agent's copy of `receipt["executed_sql"]`. Instead, it fetches the immutable BigQuery job record via `bq_client.get_job(receipt["job_id"])` and confirms `job.state == "DONE"`, `job.project == expected_project`, `job.use_legacy_sql is False`, `canonicalize_googlesql(job.query) == canonicalize_googlesql(contract_sql)`, and `job.query_parameters == receipt["parameters"]`.
2. **Fidelity Verification:** Even if the agent ran the right SQL, it could still round or inflate the displayed figure (`0.4466` -> `0.55`). `attest_sql_equality()` reads `list(job.result())` directly from the authoritative job and compares every row against `receipt["result"]`.
3. **Why Finite-State `O(n)` Tokenization Beats Regex Stripping:** Regular expressions with nested quantifiers over comments or escaped triple-quoted strings suffer catastrophic backtracking (**ReDoS**, `CWE-1333`). A single-pass finite-state scanner touches every character at most once after enforcing `len(sql.encode("utf-8")) <= 65_536`:

$$T_{\text{lex}}(n) \le c \cdot n \quad \text{for all } n \le 65{,}536 \text{ bytes}$$

```python
from okf_lab.attestation import canonicalize_googlesql

q1 = "SELECT /* gross margin */ ROUND(SUM(net_revenue), 2) FROM okf_workshop.orders;"
q2 = "select\n  round(sum(net_revenue), 2)\nfrom okf_workshop.orders  -- trailing comment"
assert canonicalize_googlesql(q1) == canonicalize_googlesql(q2)  # Equivalent tokens!
```

Cosmetic formatting differences (case of keywords, newlines, trailing single `;`, comments) canonicalize identically, while any semantic change (different table, dropped `LEFT JOIN`, extra predicate, altered constant, swapped parameter) changes the canonical token tuple immediately.

## Authoritative `sql_equality` Verification Flow

```mermaid
flowchart LR
    CONTRACT["OKF Contract (computations/gross-margin-period.md)"] --> TOK1["O(n) canonicalize_googlesql (<= 64 KB)"]
    RECEIPT["Agent Receipt (job_id, parameters, claimed result)"] --> LOOKUP["Authoritative Re-Read: bq_client.get_job(job_id)"]
    LOOKUP --> CHECK1["Verify state==DONE, project==expected, use_legacy_sql==False"]
    CHECK1 --> TOK2["O(n) canonicalize_googlesql(job.query)"]
    TOK1 --> EQ{"Tokens, Params & Result Rows Match Exactly?"}
    TOK2 --> EQ
    EQ -->|"All Match"| PASS["AttestationVerdict(ok=True, stale_warning=...)"]
    EQ -->|"Any Mismatch / Error"| FAIL["AttestationVerdict(ok=False) -> Suppress Value"]
```

### Authoritative Verification Matrix (`attest_sql_equality`)

| Verification Check | Authoritative Source | Failure Mode Caught | Verdict on Mismatch |
| :--- | :--- | :--- | :---: |
| **Contract completeness** | `doc.frontmatter` (`type`, `runtime`, `attester`, SQL) | Unattested or non-`Attested Computation` concept | `ok=False` |
| **Job completion & project** | `job.state == "DONE"`, `job.project == expected_project` | Running/failed job or cross-project billing confusion | `ok=False` |
| **SQL dialect** | `job.use_legacy_sql is False` | Legacy SQL syntax divergence | `ok=False` |
| **Canonical token equality** | `canonicalize_googlesql(job.query)` vs. contract SQL | Dropped join, swapped table, extra `WHERE`, DML/DDL | `ok=False` |
| **Parameter parity** | `job.query_parameters` vs. `receipt["parameters"]` | Agent ran Q1 dates while claiming Q4 dates | `ok=False` |
| **Result row fidelity** | `list(job.result())` vs. `receipt["result"]` | Spoofed or mis-rounded display figure | `ok=False` |
| **Freshness overlay** | `is_stale(doc.frontmatter, as_of=as_of)` | Valid execution on an expired metric definition | `stale_warning` attached |

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in `--dry-run` mode to:

1. Tokenize and canonicalize GoogleSQL variants (`#`, `--`, `/* */` comments, `\r` line endings, triple-quoted strings, `@param` bindings) via `tokenize_googlesql()` and `canonicalize_googlesql()`.
2. Confirm that `canonicalize_googlesql()` blocks **both** bare `INFORMATION_SCHEMA` and backticked `` `acme-retail.okf_workshop.INFORMATION_SCHEMA.TABLES` `` references.
3. Verify an authoritative 4-component COGS job record (constructed with stdlib `types.SimpleNamespace`) through `attest_sql_equality()` — confirming `verdict.ok is True` when formatted with different comments/casing, and `verdict.ok is False` when `job.project`, `job.state`, or `job.query_parameters` diverge.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "04.3_deterministic_attesters_and_provenance_fidelity",
  "cosmetic_variants_equal": true,
  "backticked_information_schema_blocked": true,
  "authoritative_verdict": {
    "ok": true,
    "concept_id": "computations/gross-margin-period",
    "job_id": "bq-job-2026q1-0001",
    "stale_warning": null
  },
  "provenance_mismatch_checks": {
    "wrong_project_blocked": true,
    "running_state_blocked": true,
    "param_mismatch_blocked": true
  }
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 04.3 tokenizer and deterministic attester demo offline
uv run python 04_attested_computations_and_runtime_verification/04.3_deterministic_attesters_and_provenance_fidelity/demo.py --dry-run

# 2. Run the reference solution
uv run python 04_attested_computations_and_runtime_verification/04.3_deterministic_attesters_and_provenance_fidelity/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `compare_sql_canonically(sql_a, sql_b)` — canonicalize both queries using `canonicalize_googlesql()` and return `{"equal": bool, "token_count_a": int, "token_count_b": int}`.
2. `verify_job_provenance_and_fidelity(doc, bundle_root, receipt, job_client, *, expected_project, as_of=None)` — invoke `attest_sql_equality()` and return a dict containing `ok`, `reason`, `stale_warning`, and `display_permitted` (strictly `verdict.ok`).
3. `audit_metadata_and_dml_blocks(sql_probes)` — pass each probe string to `canonicalize_googlesql()` and verify that every DML/DDL, multi-statement, or bare/backticked `INFORMATION_SCHEMA` probe raises `SqlGuardError`.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Attester Edge Cases

| Edge Case | Input Probe | Observed Behavior | Why It Matters |
| :--- | :--- | :--- | :--- |
| **Token-boundary comment** | `SELECT/**/1` | Tokens `("SELECT", "1")` (never merged to `SELECT1`) | Prevents comment-based keyword obfuscation |
| **Backticked `INFORMATION_SCHEMA`** | ``SELECT * FROM `acme-retail.okf_workshop.INFORMATION_SCHEMA.TABLES` `` | Raises `SqlGuardError` | Closes backtick bypass around metadata views |
| **Parameter date drift** | Job ran `2025-01-01`..`2025-03-31`, receipt claims `2026-01-01`..`2026-03-31` | `attest_sql_equality()` returns `ok=False` | Prevents stale period reuse under current labels |
| **Incomplete job state** | `job.state = "RUNNING"` | `attest_sql_equality()` returns `ok=False` | Prevents attesting partial or unfinalized results |
| **Cross-project job** | `job.project = "sandbox-proj"` vs. `expected_project = "acme-retail"` | `attest_sql_equality()` returns `ok=False` | Guarantees rows came from the governed production project |

## Key Takeaways

- Never trust `receipt["executed_sql"]` or agent prose — always re-read the authoritative BigQuery `job_id` to verify SQL, parameters, project, completion state, and output rows.
- A single-pass `O(n)` finite-state tokenizer with a `64 KB` ceiling eliminates regex backtracking and comment/quote smuggling cleanly.
- Rejecting algebraic SQL rewrites is a feature, not a limitation: OKF v0.3 prohibits agents from modifying sanctioned computation SQL.

## Deterministic Attester Design Checklist

1. **Treat Receipts Strictly as Unverified Claims:** Use `receipt["job_id"]` solely as a lookup key into `bq_client.get_job(job_id)`; verify `query`, `query_parameters`, `project`, `state`, `use_legacy_sql`, and `result()` directly from the returned job object.
2. **Preserve Case Inside String Literals and Parameters:** Uppercase unquoted SQL keywords (`SELECT`, `FROM`, `LEFT`, `JOIN`) while leaving string constants (`'COMPLETED'`) and parameter names (`@start_date`) case-exact so semantic filter tampering is caught immediately.
3. **Inspect Backticked Identifiers Segment-by-Segment:** Split backticked BigQuery identifiers on `.` and reject any segment containing `INFORMATION_SCHEMA` (case-insensitive) alongside bare keyword checks.
4. **Fail Closed on Client Errors:** Catch network errors, missing jobs (`NotFound`), malformed receipt keys, and unfinished job states (`RUNNING`, `PENDING`) and return `AttestationVerdict(ok=False, ...)`.
5. **Propagate Freshness Independently:** Compute `is_stale(doc.frontmatter, as_of=as_of)` on every call so callers receive `stale_warning` even when SQL provenance and result fidelity pass.

## Self-Check Review Questions

1. **Why did lowercasing the entire `gross-margin-period.md` SQL string fail canonical equality?**
   <details><summary>Answer</summary>Lowercasing the whole string also changed the string literal `'COMPLETED'` to `'completed'`. `canonicalize_googlesql()` intentionally uppercases only unquoted SQL keywords while preserving exact case inside string literals so filter changes never slip through.</details>
2. **What stops an agent from running a valid query on a sandbox project and submitting its `job_id` as production proof?**
   <details><summary>Answer</summary>`attest_sql_equality()` compares authoritative `job.project` against `expected_project` and fails closed (`ok=False`) on any mismatch.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF v0.3 Specification (`SPEC.md`) | [OKF v0.3 Specification](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Attested Computations Guide | [`skills/okf-generate/references/attested-computations.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md) |
| Acme Retail Attesters Index | [`bundles/acme_retail/attesters/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/attesters/index.md) |
| Acme Retail `gross-margin-period.md` | [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
