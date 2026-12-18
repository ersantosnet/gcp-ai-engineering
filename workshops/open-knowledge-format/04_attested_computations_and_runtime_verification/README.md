# Module 04 — Attested Computations & Runtime Verification

Module 04 builds the **deterministic runtime verification layer** of Open Knowledge Format (OKF v0.3). Knowing that a metric definition was `human-reviewed` in Git is not enough if an AI assistant still improvises SQL at query time, drops a `LEFT JOIN`, swaps a staging table, or hallucinates a rounded summary figure. OKF v0.3 closes that gap with its fifth first-class property — **Attestation** — centered on its sole normative concept type **`type: Attested Computation`**.

**Workshop Hub:** [Open Knowledge Format (OKF v0.3) Workshop](../README.md) · **Lecture:** [Lecture 04](../lectures/04_attested_computations_and_runtime_verification.md) · **ADR:** [ADR-04](../architectures/04_adr_deterministic_sql_attestation.md) · **Cheatsheet:** [`Attested Computation` & `sql_equality`](../cheatsheets/03_attested_computation_and_sql_equality.md)

```mermaid
flowchart LR
    C["04.1 Attested Computation Contract (runtime, parameters, executor, attester)"] --> E["04.2 Safe BigQuery Execution (@param, >= 50 MiB Cap, Ephemeral Receipts)"]
    E --> A["04.3 Deterministic Attester (O(n) GoogleSQL Tokenizer + get_job Re-Read)"]
    A --> B["04.4 Fail-Closed Break-It Lab (6 Adversarial Attacks Blocked)"]
    B --> M5["Module 05: Knowledge Catalog Integration & Sync"]
```

## Module Learning Objectives

1. **Author conformant `Attested Computation` contracts (`04.1`):** Structure `runtime`, typed `parameters`, inline `## Computation` or external `computation` files, `executor: { resource, receipt }`, and `attester`, while enforcing inspect-only handling on `python`/`postgres`/`dbt`/`looker` runtimes.
2. **Execute BigQuery computations safely without string interpolation (`04.2`):** Bind caller inputs strictly through BigQuery named `@param` query parameters, validate identifiers via strict allowlist regexes, attach `okf_concept` labels, enforce `use_legacy_sql=False` and `maximum_bytes_billed >= 50 MiB`, and keep receipts ephemeral.
3. **Verify provenance and fidelity deterministically (`04.3`):** Tokenize and canonicalize GoogleSQL in linear `O(n)` time (`<= 64 KB`, zero backtracking regexes) and verify authoritative BigQuery job metadata (`job.query`, `job.query_parameters`, `job.project`, `job.state == "DONE"`, `job.result()`) with `attest_sql_equality()`.
4. **Defeat six adversarial attacks fail-closed (`04.4`):** Reproduce and block dropped COGS `LEFT JOIN`s, staging table swaps, unauthorized `WHERE` filters, spoofed display figures, `#`/`--`/`/* */`/`\r`/triple-quote/`;` smuggling, and `100 KB` ReDoS payloads with stale overlays.

## Lesson Directory

| Lesson | Core APIs & Contracts | Key Fixtures & Artifacts | Files |
| :--- | :--- | :--- | :--- |
| **[04.1 — Attested Computation Contract Design](./04.1_attested_computation_contract_design/README.md)** | `extract_computation_block`, `EXECUTION_PERMITTED_RUNTIMES`, `INSPECT_ONLY_RUNTIMES`, `validate_bundle` (`E220`/`I206`) | `computations/gross-margin-period.md`, `computations/revenue-ytd.md`, `skills/run-on-bq.md` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[04.2 — Safe BigQuery Parameterized Execution](./04.2_safe_bigquery_parameterized_execution/README.md)** | `build_bq_query_job_config`, `execute_attested_bq`, `validate_bq_identifier`, `check_fqn_allowed`, `MIN_BYTES_BILLED` | `demo.sql` (4-COGS + YTD revenue), ephemeral temp receipts | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |
| **[04.3 — Deterministic Attesters & Provenance Fidelity](./04.3_deterministic_attesters_and_provenance_fidelity/README.md)** | `tokenize_googlesql`, `canonicalize_googlesql`, `extract_sql_table_fqns`, `attest_sql_equality`, `AttestationVerdict` | `attesters/sql_equality.py`, `computations/gross-margin-period.md` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[04.4 — Fail-Closed Break-It Adversarial Attestation](./04.4_fail_closed_break_it_adversarial_attestation/README.md)** | `tokenize_googlesql`, `canonicalize_googlesql`, `attest_sql_equality` (`ok=False` + `stale_warning`) | 6 adversarial attack cases against 4-component COGS contract | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |

## Quick Offline Verification Commands

Run all Module 04 demonstrations offline (`--dry-run`, zero GCP charges, zero residual `receipts/` artifacts):

```bash
cd workshops/open-knowledge-format
uv run python 04_attested_computations_and_runtime_verification/04.1_attested_computation_contract_design/demo.py --dry-run
uv run python 04_attested_computations_and_runtime_verification/04.2_safe_bigquery_parameterized_execution/demo.py --dry-run
uv run python 04_attested_computations_and_runtime_verification/04.3_deterministic_attesters_and_provenance_fidelity/demo.py --dry-run
uv run python 04_attested_computations_and_runtime_verification/04.4_fail_closed_break_it_adversarial_attestation/demo.py --dry-run
```

## Official Documentation Links

| Topic | Official Reference |
| :--- | :--- |
| OKF v0.3 Specification | [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Attested Computations Authoring Guide | [`skills/okf-generate/references/attested-computations.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md) |
| Acme Retail `gross-margin-period.md` | [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md) |
| Acme Retail `run-on-bq.md` Executor | [`bundles/acme_retail/skills/run-on-bq.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/skills/run-on-bq.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
