# 03.1 — Spec Validation & CI Gates

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · **Module Hub:** [Module 03 — Validation, Scanning & Reference Bundles](../README.md) · **Lecture:** [Lecture 03](../../lectures/03_validation_scanning_and_reference_bundles.md)

An OKF v0.3 bundle is plain text checked into Git, which means anyone can accidentally add YAML frontmatter to a subdirectory `index.md`, paste a malformed timestamp into `stale_after`, create a `superseded_by` cycle, or leave a broken relative link behind after renaming a table file. Waiting for an AI agent to stumble on broken metadata in production turns cheap syntax mistakes into hallucinated metrics.

This lesson builds deterministic CI gates using `okf_lab.validator.validate_bundle()` (`--json`, `--strict`), dissects the exact Error (`E*`), Warning (`W*`), and Info (`I*`) diagnostic taxonomy, and maps our Python validator directly to the three leading OKF community linters: **`okflint`**, **`OKF-Schema`**, and **`okf-cli`**.

## 🧠 Intuition First

Think of an OKF CI validator like an airport pre-flight checklist split into three distinct severity buckets rather than one noisy wall of warnings:

1. **Errors (`E*`) are red-tag mechanical faults.** A duplicate YAML key (`E103`), a frontmatter block on a subdirectory `index.md` (`E201`), an out-of-order `log.md` date (`E202`), an invalid RFC 3339 date (`E212`), a missing `runtime` on an `Attested Computation` (`E220`), or an escaping path / `superseded_by` cycle (`E230`) breaks consumer invariants. The bundle cannot ship (`ok=False` in both default and `--strict` modes).
2. **Warnings (`W*`) are advisory cabin advisories that become blocking only under `--strict`.** A human-oriented `README.md` lacking a `type` key emits `W120`; a broken relative link emits `W130`; a `superseded_by` link on an active concept emits `W140`; an unrecognized lifecycle key like `ttl` or `verified_at` emits `W150`. Teams often start with default CI (`strict=False`) during onboarding and flip `--strict` on once the bundle stabilizes.
3. **Info (`I*`) diagnostics are operational telemetry, never build breakers.** A historical verification older than `generated.at` (`I204`), an expired `stale_after` timestamp (`I205`), or an `Attested Computation` still missing its `attester` (`I206`) tells stewards what to refresh next without halting unrelated PRs.

Why do deterministic validators scale cleanly across large repositories? Each file is parsed once under strict byte caps (`1 MiB` file cap, `64 KB` frontmatter cap), giving linear scan cost in the number of concepts $N$ and links $E$:

$$T_{\text{validate}}(N, E) = \mathcal{O}(N + E)$$

```python
# Linear CI gate scaling: 500 concepts with ~4 links each stays sub-second
concepts, avg_links = 500, 4
total_checks = concepts + concepts * avg_links  # 2,500 deterministic operations
```

Because `okf_lab/validator.py` makes zero network calls and zero LLM calls, every pull request receives identical pass/fail verdicts in milliseconds.

## Validation Pipeline & Linter Ecosystem

```mermaid
flowchart LR
    PR["Pull Request Changes (data/bundles/*)"] --> PARSE["YAML 1.2 SafeLoader (1 MiB / 64 KB Caps)"]
    PARSE -->|"Parse / Cap Error"| E1["Errors E100-E106 (Always Fail)"]
    PARSE --> RULES["OKF v0.3 Spec Checks (index.md, log.md, Trust, Links, Cycles)"]
    RULES --> E2["Errors E201-E230 (Always Fail)"]
    RULES --> W1["Warnings W120-W150 (Fail Only Under --strict)"]
    RULES --> I1["Info I204-I206 (Telemetry Only)"]
    E1 --> GATE["CI Verdict (ok=True / ok=False + --json Report)"]
    E2 --> GATE
    W1 --> GATE
    I1 --> GATE
```

### `okf_lab.validator` Diagnostic Code Matrix

| Severity | Code(s) | Trigger Condition | Default (`strict=False`) | Strict (`--strict`) |
| :---: | :--- | :--- | :---: | :---: |
| **Error** | `E100`–`E106` | Missing bundle dir (`E100`), `> 1 MiB` file (`E101`), `> 64 KB` frontmatter (`E102`), duplicate key (`E103`), alias/anchor (`E104`), custom YAML tag (`E105`), depth/node cap (`E106`) | **FAIL** | **FAIL** |
| **Error** | `E201`, `E202` | Subdirectory `index.md` contains frontmatter (`E201`); `log.md` has frontmatter, bad `## YYYY-MM-DD` heading, or non-descending dates (`E202`) | **FAIL** | **FAIL** |
| **Error** | `E210`–`E213` | `generated` missing `by` (`E210`), `verified[]` missing `by`/`at` (`E211`), malformed RFC 3339 timestamp (`E212`), `sources[]` missing `resource` (`E213`) | **FAIL** | **FAIL** |
| **Error** | `E220`, `E230` | `Attested Computation` missing `runtime` (`E220`); forbidden URI scheme, path escape, or `superseded_by` cycle (`E230`) | **FAIL** | **FAIL** |
| **Warning** | `W120`, `W130`, `W140`, `W150` | Non-concept `.md` (`W120`), broken relative link (`W130`), `superseded_by` on non-deprecated doc (`W140`), non-standard lifecycle key (`W150`) | PASS | **FAIL** |
| **Info** | `I204`, `I205`, `I206` | Historical verification (`verified[].at < generated.at`, `I204`), stale concept (`now >= stale_after`, `I205`), incomplete `Attested Computation` (`I206`) | PASS | PASS |

### Ecosystem Linter Comparison (`okflint`, `OKF-Schema`, `okf-cli`)

| Tool | Language | Rule Structure & Exit Contract | Best Used For |
| :--- | :--- | :--- | :--- |
| **`okf_lab/validator.py`** | Python `3.12+` | `E*` errors, `W120`–`W150` warnings, `I204`–`I206` info; `--json` and `--strict` | In-repo Python pipelines, ADK pre-flight checks, and deterministic unit tests |
| **`okflint`** | Python `3.12+` | **Core** (`F001`–`F002`, `R001`–`R002`, exit `1`), **Profile** (`F101`–`F106`, `S101`–`S102`, exit `1`), **Hygiene** (`L001`–`L003`, `S201`, `R201`, `F201`, exit `0`); `okflint audit` always exits `0` | Layered org policy profiles and non-blocking hygiene dashboards |
| **`OKF-Schema`** | Python | Team-authored per-`type` JSON, YAML, or JSON5 schemas under `_schema/` | Enforcing custom frontmatter shapes on org-specific types (e.g., `BigQuery Table`, `Policy`) |
| **`okf-cli`** (`rierek`) | Go | `35` `okf/*` spec rules (`34` mapped + `okf/bundle/version`) + `26` `kc/*` Knowledge Catalog rules (`okf check --strict`, `okf migrate`) | Fast single-binary polyglot CI runners and Knowledge Catalog pre-sync linting |

## Hands-On Walkthrough

In our synthetic reference bundle `data/bundles/acme_retail_v03/`:

- `validate_bundle(acme_retail_v03, strict=False)` returns **`ok=True`** while emitting `W120` on the non-concept `README.md`, `I204` on `metrics/gross-margin-legacy.md` (its `2024-06-15` verification predates `generated.at: 2026-09-01`), and `I205` because `stale_after: "2025-01-01"` has passed.
- `validate_bundle(acme_retail_v03, strict=True)` returns **`ok=False`** because `W120` is promoted to a blocking failure.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "03.1_spec_validation_and_ci_gates",
  "acme_retail_default": {
    "ok": true,
    "strict": false,
    "concept_count": 9,
    "error_count": 0,
    "warning_count": 1,
    "info_count": 2
  },
  "acme_retail_strict": {
    "ok": false,
    "strict": true,
    "warning_codes": ["W120"]
  },
  "break_it_codes_verified": ["E103", "E201", "E202", "E220", "E230", "W150"]
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run the Lesson 03.1 demo (offline --dry-run default)
uv run python 03_validation_scanning_and_reference_bundles/03.1_spec_validation_and_ci_gates/demo.py --dry-run

# 2. Invoke the standalone validator CLI directly in JSON and strict modes
uv run python -m okf_lab.validator data/bundles/acme_retail_v03 --json
uv run python -m okf_lab.validator data/bundles/acme_retail_v03 --strict || echo "Strict gate caught W120 as expected"

# 3. Run the reference solution
uv run python 03_validation_scanning_and_reference_bundles/03.1_spec_validation_and_ci_gates/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `evaluate_ci_gate(bundle_root, *, strict=False, as_of=None)` — run `validate_bundle()` and return a structured CI summary dict (`ok`, `exit_code`, `concept_count`, `error_codes`, `warning_codes`, `info_codes`).
2. `classify_findings_by_severity(report)` — group a `ValidationReport`'s findings into `{"error": [...], "warning": [...], "info": [...]}` sorted deterministically by `(code, path)`.
3. `audit_mutated_bundle_scenarios(base_bundle_root)` — copy `base_bundle_root` into an ephemeral `tempfile.TemporaryDirectory()`, inject at least four conformance faults (`E201`, `E202`, `E220`, `E230`), and verify that every fault triggers its exact expected error code.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & CI Failure Modes

| Attack / Drift Scenario | Mutated File in Ephemeral Temp Copy | Expected Diagnostic | Why It Matters in Production |
| :--- | :--- | :---: | :--- |
| **Frontmatter in subdir `index.md`** | `tables/index.md` adds `--- title: Tables ---` | `E201` (Error) | Violates OKF v0.3 root-only index metadata rule; confuses directory-level parsers |
| **Out-of-order `log.md`** | `log.md` appends `## 2026-12-31` below `## 2026-11-20` | `E202` (Error) | Consumers stop reading `log.md` at the top entries and miss recent deprecations |
| **Missing `runtime` on computation** | `computations/gross-margin-period.md` drops `runtime:` | `E220` (Error) | Executors cannot determine parameter syntax (`@param` vs. `$1`) safely |
| **Duplicate YAML key** | Concept defines `status: stable` and `status: deprecated` | `E103` (Error) | Silent last-key-wins parsing hides lifecycle tampering across YAML libraries |
| **Cycle in `superseded_by`** | `A -> B -> A` deprecated loop | `E230` (Error) | Infinite redirect loop hangs naive agent consumers |
| **Non-standard lifecycle key** | Concept sets `ttl: 30d` instead of `stale_after` | `W150` (Warning) | OKF v0.3 consumers ignore `ttl`, leaving stale definitions unflagged |

## Key Takeaways

- Separate CI findings into **Errors (`E*`)**, **Warnings (`W*`)**, and **Info (`I*`)** so teams never ignore genuine structural bugs due to warning fatigue.
- Always run Break-It mutation tests inside `tempfile.TemporaryDirectory()` so source bundles stay pristine and reproducible.
- Pair `okf_lab.validator` with `okflint` profiles, `OKF-Schema`, or `okf-cli` when your organization enforces custom per-`type` fields or Knowledge Catalog governance rules.

## Production CI Rollout Checklist

1. **Stage 1 (Onboarding):** Run `python -m okf_lab.validator <bundle_root> --json` in PR workflows with `strict=False` so `E*` structural errors block merges immediately while `W120`–`W150` warnings appear as PR annotations.
2. **Stage 2 (Hardening):** Remediate broken relative links (`W130`), misplaced `superseded_by` pointers (`W140`), and legacy keys (`W150`), then enable `--strict` once every human-facing note either moves outside the bundle or carries an explicit team policy.
3. **Stage 3 (Stewardship Telemetry):** Archive `I204` (historical verifications) and `I205` (expired `stale_after` timestamps) from `--json` output into weekly data-steward review queues without blocking unrelated schema PRs.
4. **Stage 4 (Domain Schema Layering):** Add `OKF-Schema` per-`type` schemas or `okflint` organization profiles when business units require mandatory custom extensions (such as `x-acme-domain` or owner tags).

## Self-Check Review Questions

1. **Why does `acme_retail_v03` pass with `strict=False` yet fail with `strict=True`?**
   <details><summary>Answer</summary>The bundle contains a human-oriented `README.md` without YAML frontmatter or a `type` key, which triggers advisory warning `W120`. Default mode fails only on `E*` errors, whereas `--strict` promotes any warning into a failing CI exit code (`1`).</details>
2. **Why do `I204` and `I205` never fail `--strict` CI builds?**
   <details><summary>Answer</summary>Both codes are severity `info`. Time-dependent staleness (`I205`) and historical verification trails (`I204`) should route to stewardship triage rather than unexpectedly breaking unrelated pull requests on the morning a `stale_after` date rolls over.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF Validator Guide | [OKF Validator (`okf.md/validator`)](https://okf.md/validator) |
| OKF v0.3 Specification | [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| OKF Tools Directory | [OKF Tools (`okf.md/tools`)](https://okf.md/tools) |
| Acme Retail Reference Bundle | [Acme Retail `index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/index.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
