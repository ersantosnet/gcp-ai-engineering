# 04.1 — Attested Computation Contract Design

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) · **Module Hub:** [Module 04 — Attested Computations & Runtime Verification](../README.md) · **Lecture:** [Lecture 04](../../lectures/04_attested_computations_and_runtime_verification.md)

OKF v0.3 deliberately leaves concept types open (`BigQuery Table`, `Metric`, `Policy`, `Reference`) with **one** normative exception: **`type: Attested Computation`**. Why? Because high-stakes numbers — quarterly gross margin, recognized revenue, compliance ratios — cannot rely on an LLM regenerating SQL from prose. An `Attested Computation` turns a verified metric into a strict, parameterized execution contract paired with an independent deterministic verifier.

This lesson dissects every frontmatter field of `type: Attested Computation`, contrasts inline `## Computation` blocks with external `computation:` asset links, and enforces the workshop's runtime allowlist (`bigquery` executable vs. `python`/`postgres`/`dbt`/`looker` inspect-only).

## 🧠 Intuition First

Separate **authoring trust** from **execution proof** the same way financial auditing separates accounting policy from transaction receipts:

1. **The Contract (`computations/gross-margin-period.md`):** Declares the exact sanctioned SQL, its execution `runtime`, the typed `parameters` holes (`@start_date`, `@end_date`), the `executor` runbook (`../skills/run-on-bq.md`), and the consumer-side `attester` (`../attesters/sql_equality.py`). The agent is **forbidden** from rewriting the query — it only fills declared parameter holes.
2. **Inline vs. External Code:** Small queries sit directly under a `## Computation` heading inside a fenced code block, while large or shared SQL templates can live in a separate file referenced by `computation: ./query.sql` (resolved strictly inside the bundle via `resolve_okf_link()`).
3. **Runtime Allowlisting (`CWE-94` Defense):** Declaring `runtime: python` documents a Python computation contract cleanly, but an untrusted knowledge bundle must never trigger `exec()` or `eval()` inside an AI agent process. `okf_lab/attestation.py` restricts execution strictly to `EXECUTION_PERMITTED_RUNTIMES = {"bigquery"}` and treats `INSPECT_ONLY_RUNTIMES = {"python", "postgres", "dbt", "looker"}` as static declarations that raise `AttestationError` if passed to `execute_attested_bq()`.

With $P$ declared typed parameters and $R$ required parameters, the valid input space is strictly constrained to declared names and coerced types rather than free-form SQL strings:

$$\mathcal{V}_{\text{params}} = \lbrace \mathbf{x} \mid \text{keys}(\mathbf{x}) \subseteq \mathcal{P}_{\text{declared}} \land \mathcal{P}_{\text{required}} \subseteq \text{keys}(\mathbf{x}) \rbrace$$

```python
# Declared contract parameters vs. runtime allowlist
EXECUTION_PERMITTED = frozenset({"bigquery"})
INSPECT_ONLY = frozenset({"python", "postgres", "dbt", "looker"})
is_executable = "python" in EXECUTION_PERMITTED  # False -> inspect-only!
```

## `Attested Computation` Contract Anatomy

```mermaid
flowchart TB
    DOC["type: Attested Computation (YAML 1.2 Frontmatter + Markdown)"] --> RT["runtime (Required: E220 if missing)"]
    DOC --> PARAMS["parameters[] (Typed holes: name, type, required)"]
    DOC --> CODE["Computation Source (External path OR ## Computation fence)"]
    DOC --> EXEC["executor (resource + expected receipt keys)"]
    DOC --> ATT["attester (Deterministic verifier; I206 if missing)"]
    RT -->|"bigquery"| RUN["Execution Permitted (run-on-bq)"]
    RT -->|"python / postgres / dbt / looker"| INSP["Inspect-Only Declaration (AttestationError on execute)"]
```

### Normative Frontmatter Schema Reference

| Field | Required? | Validator Code | Semantics & Example (`gross-margin-period.md`) |
| :--- | :---: | :---: | :--- |
| `type` | Yes | Concept rule | Exact string `Attested Computation` |
| `runtime` | **Yes** | `E220` (Error) | Target engine: `bigquery` (executable) or `python`/`postgres`/`dbt`/`looker` (inspect-only) |
| `parameters` | Optional | Config guard | List of `{ name, type, required }` (`date`, `integer`, `string`, `float`, `boolean`, `timestamp`) |
| `computation` | Optional | `W130`/`E230` | External bundle-relative path resolved via `resolve_okf_link()`; falls back to `## Computation` fence |
| `executor` | Optional | — | `{ resource: ../skills/run-on-bq.md, receipt: [job_id, executed_sql, parameters, result] }` |
| `attester` | Recommended | `I206` (Info) | `{ resource: ../attesters/sql_equality.py }`; **must be present** before displaying attested results |

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in `--dry-run` mode to:

1. Inspect both `Attested Computation` contracts in `data/bundles/acme_retail_v03/computations/` (`gross-margin-period.md` and `revenue-ytd.md`) via `parse_okf_file()` and `extract_computation_block()`.
2. Construct two temporary contracts inside `tempfile.TemporaryDirectory()`: an external-file BigQuery contract (`computation: ./external_query.sql`) and an inspect-only `runtime: python` contract.
3. Verify that `extract_computation_block()` reads both inline and external contracts cleanly, while `execute_attested_bq()` refuses to execute the `runtime: python` contract (`AttestationError`), and `validate_bundle()` flags missing `runtime` (`E220`) and missing `attester` (`I206`).

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "04.1_attested_computation_contract_design",
  "acme_computations": {
    "computations/gross-margin-period": {
      "runtime": "bigquery",
      "executable": true,
      "parameters": ["start_date", "end_date"],
      "has_attester": true
    },
    "computations/revenue-ytd": {
      "runtime": "bigquery",
      "executable": true,
      "parameters": ["fiscal_year"],
      "has_attester": true
    }
  },
  "external_file_extraction_ok": true,
  "python_runtime_blocked_with_attestation_error": true
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Inspect Attested Computation contracts and runtime allowlist checks offline
uv run python 04_attested_computations_and_runtime_verification/04.1_attested_computation_contract_design/demo.py --dry-run

# 2. Run the reference solution
uv run python 04_attested_computations_and_runtime_verification/04.1_attested_computation_contract_design/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `inspect_computation_contract(bundle_root, concept_rel_path)` — parse the OKF document, extract `(runtime, code)` via `extract_computation_block()`, and return a contract summary indicating whether `runtime in EXECUTION_PERMITTED_RUNTIMES`, whether `attester` is declared, and the declared parameter names.
2. `audit_runtime_execution_policy(runtime_name)` — classify a runtime string into `"executable"`, `"inspect_only"`, or `"unsupported"` using `EXECUTION_PERMITTED_RUNTIMES` and `INSPECT_ONLY_RUNTIMES`.
3. `verify_python_runtime_refusal(cfg)` — create a temporary `runtime: python` `Attested Computation` inside `tempfile.TemporaryDirectory()`, verify `extract_computation_block()` succeeds for static inspection, and assert `execute_attested_bq()` raises `AttestationError`.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Contract Design Failure Modes

| Misconfiguration | Trigger in Lab | Observed Diagnostic / Exception | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Missing `runtime` key** | Omit `runtime:` from an `Attested Computation` | `validate_bundle()` emits `E220` (`ok=False`) | Block PR merge in CI whenever `E220` fires |
| **Missing `attester` or code block** | Omit `attester:` or `## Computation` fence | `validate_bundle()` emits `I206`; `attest_sql_equality()` returns `ok=False` | Never badge an output as attested without a declared deterministic attester |
| **Untrusted `runtime: python` execution** | Pass `runtime: python` concept to `execute_attested_bq()` | Raises `AttestationError` fail-closed | Treat non-BigQuery runtimes strictly as inspect-only contracts |
| **Escaping external `computation:` path** | Set `computation: ../../../etc/passwd` | `extract_computation_block()` wraps `PathSecurityError` into `AttestationError` | Resolve every external file path strictly through `resolve_okf_link()` |
| **Oversized external SQL file (`> 64 KB`)** | Reference a `70 KB` external `.sql` asset | Raises `AttestationError` (`MAX_SQL_BYTES` exceeded) | Split sprawling queries into modular certified views or CTEs under `64 KB` |

## Key Takeaways

- `type: Attested Computation` is OKF v0.3's sole normative type because financial and operational numbers require reproducible, non-LLM execution proof.
- Separate contract inspection from execution: allow static inspection of `python`/`postgres`/`dbt`/`looker` contracts while restricting runtime execution strictly to `bigquery`.
- Consumers must never present a value as attested if `runtime`, `attester`, or the computation code block is absent.

## Contract Authoring & Security Review Checklist

1. **Declare Explicit `runtime`:** Always set `runtime: bigquery` (executable) or an inspect-only runtime (`python`, `postgres`, `dbt`, `looker`); missing `runtime` breaks CI with `E220`.
2. **Type Every Parameter Hole:** Specify `name`, `type` (`date`, `integer`, `float`, `string`, `boolean`, `timestamp`), and `required: true|false` for every placeholder referenced in the query so executors reject malformed or undeclared arguments up front.
3. **Prefer Inline `## Computation` for Concise SQL:** Keep short queries inline for single-file PR reviews, and use `computation: ../queries/file.sql` (resolved strictly inside the bundle) only when multiple tools share a standalone `.sql` asset.
4. **Always Pair `executor` and `attester`:** Declare both `executor.resource` (plus required receipt fields) and `attester.resource` so validation clears `I206` and downstream consumers know exactly how to verify receipts.
5. **Never Execute Untrusted Scripting Runtimes:** Treat `runtime: python` contracts strictly as documentation artifacts unless executed inside a dedicated hardened sandbox outside the agent process.

## Self-Check Review Questions

1. **Why is `type: Attested Computation` the only normative concept type in OKF v0.3?**
   <details><summary>Answer</summary>Most concept types (`Table`, `Metric`, `Policy`) only describe knowledge for human and LLM reading, whereas `Attested Computation` drives deterministic machine execution and verification requiring interoperable `runtime`, `parameters`, `executor`, and `attester` keys.</details>
2. **What happens if `execute_attested_bq()` is called on a `runtime: python` contract?**
   <details><summary>Answer</summary>It fails closed immediately by raising `AttestationError` because only `bigquery` is in `EXECUTION_PERMITTED_RUNTIMES`, preventing arbitrary code execution (`CWE-94`) from untrusted bundles.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF v0.3 Specification (`SPEC.md`) | [OKF v0.3 Specification](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Upstream Attested Computations Guide | [`skills/okf-generate/references/attested-computations.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md) |
| Acme Retail `gross-margin-period.md` | [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md) |
| Acme Retail `revenue-ytd.md` | [`bundles/acme_retail/computations/revenue-ytd.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/revenue-ytd.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
