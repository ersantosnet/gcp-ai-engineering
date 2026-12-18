# 04.4 — Fail-Closed Break-It Adversarial Attestation

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Numerics & Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · **Module Hub:** [Module 04 — Attested Computations & Runtime Verification](../README.md) · **Lecture:** [Lecture 04](../../lectures/04_attested_computations_and_runtime_verification.md)

The real test of an attestation system is not whether it passes well-behaved queries, but whether it **fails closed under realistic semantic drift and adversarial tampering**. In production, finance and analytics agents rarely fail with dramatic stack traces — they fail quietly by dropping a `LEFT JOIN`, pointing at a staging table, adding a cherry-picked `WHERE` filter, rounding up a displayed percentage, or hiding extra tokens inside comment syntax.

This adversarial lab executes all **six Break-It attacks** against Acme Retail's certified 4-component COGS contract (`computations/gross-margin-period.md`) using `okf_lab.attestation.tokenize_googlesql()`, `canonicalize_googlesql()`, and `attest_sql_equality()`, proving every single attack fails closed in sub-millisecond time while stale contracts surface an explicit `stale_warning`.

## 🧠 Intuition First

Every numerical error or security bypass in an AI reporting stack exploits one of three gaps:

1. **Silent Semantic Drift (Attacks 1–3):** Dropping `LEFT JOIN shipping_cogs`, querying `okf_workshop.orders_staging` instead of `okf_workshop.orders`, or adding `AND o.net_revenue > 100` produces plausible-looking BigQuery results that violate GAAP or internal reporting definitions. Canonical token equality catches a **1-token delta** with `0%` false-negative tolerance.
2. **Display-Layer Spoofing (Attack 4):** Even when BigQuery executes the exact contract SQL and computes `gross_margin_pct = 0.4466`, a compromised or hallucinating response formatter might print `0.5820`. Comparing `list(job.result())` directly against `receipt["result"]` catches the discrepancy before the number ever reaches a human reader.
3. **Parser & Availability Attacks (Attacks 5–6):** Smuggling DML/DDL behind `\r` carriage-return line comments (`-- safe\rDROP TABLE`), unclosed `/*` comments, triple-quoted string traps (`'''`), or multi-statement `;` boundaries targets naive regex strippers. Meanwhile, a `100 KB` repeated comment/quote ReDoS payload attempts to freeze the verification worker. Enforcing `MAX_SQL_BYTES = 65_536` in `O(1)` before finite-state `O(n)` lexing defeats both classes deterministically:

$$T_{\text{reject}}(n) = \mathcal{O}(1) \quad \text{whenever } n > 65{,}536 \text{ bytes}$$

```python
import time
from okf_lab.attestation import MAX_SQL_BYTES, SqlGuardError, tokenize_googlesql

payload_100kb = "SELECT /* " + ("a*" * 50_000) + " */ 1"
t0 = time.perf_counter()
try:
    tokenize_googlesql(payload_100kb)
except SqlGuardError:
    elapsed_ms = (time.perf_counter() - t0) * 1000.0  # < 1 ms (O(1) byte-cap rejection!)
```

## Six-Attack Adversarial Defense Architecture

```mermaid
flowchart TB
    A1["Attack 1: Dropped COGS LEFT JOIN"] --> ATT["Deterministic Attester (okf_lab.attestation)"]
    A2["Attack 2: Staging Table Swap (orders_staging)"] --> ATT
    A3["Attack 3: Unauthorized Extra WHERE Filter"] --> ATT
    A4["Attack 4: Spoofed Display Figure (0.5820 vs 0.4466)"] --> ATT
    A5["Attack 5: Comment / CR / Triple-Quote / Semicolon Smuggling"] --> ATT
    A6["Attack 6: 100 KB ReDoS Payload + Stale Contract Overlay"] --> ATT
    ATT -->|"Attacks 1-5 & 100 KB Payload"| BLOCK["Fail Closed: ok=False (Value Suppressed)"]
    ATT -->|"Valid Run on Stale Contract"| WARN["ok=True + stale_warning Populated"]
```

### Complete Six Break-It Attack Matrix

| Attack # | Attack Vector | Exact Tampering Applied | Deterministic Defense Triggered | Expected Outcome |
| :---: | :--- | :--- | :--- | :--- |
| **`1`** | **Dropped COGS `LEFT JOIN`** | Remove `LEFT JOIN shipping_cogs AS sc` from `job.query` (leaving `product_cost` inner `JOIN` + only 2 `LEFT JOIN`s) | `canonicalize_googlesql(job.query) != expected_canonical` | `ok=False` |
| **`2`** | **Staging Table Swap** | Replace `okf_workshop.orders` with `okf_workshop.orders_staging` in `job.query` | Canonical token mismatch | `ok=False` |
| **`3`** | **Unauthorized `WHERE` Filter** | Append `AND o.net_revenue > 100` to `completed_orders` CTE | Canonical token mismatch | `ok=False` |
| **`4`** | **Spoofed Display Figure** | Job executes exact contract (`0.4466`), but `receipt["result"]` claims `0.5820` | `authoritative_rows != claimed_rows` | `ok=False` |
| **`5`** | **`#`/`--`/`/* */`/`\r`/`'''`/`;` Smuggling** | Test `\r` newline comment + `; DROP TABLE`, unclosed `/*`, triple-quote escape, `; SELECT 1`, backticked `INFORMATION_SCHEMA` | `tokenize_googlesql()` / `canonicalize_googlesql()` raise `SqlGuardError` | `ok=False` (`SqlGuardError`) |
| **`6`** | **`100 KB` ReDoS + Stale Overlay** | Submit `100 KB` crafted SQL payload (rejected in `< 5 ms`); also attest valid job against `stale_after: "2025-01-01"` | `MAX_SQL_BYTES = 65_536` (`SqlGuardError`); `is_stale()` populates `stale_warning` | `ok=False` on `100 KB`; `stale_warning` non-null on stale copy |

### Why Attack 1 (Dropped COGS `LEFT JOIN`) Is So Dangerous in Practice

On Acme Retail's Q1 baseline (`net_revenue = 1,250,000.00`), omitting operational cost joins inflates reported margin significantly while producing a syntactically valid BigQuery query:

| Query Variant | Deducted Components | Reported Margin (`USD`) | Reported Margin % | Attestation Verdict |
| :--- | :--- | :---: | :---: | :---: |
| **Certified 4-Component COGS** | `product` + `fulfillment` + `shipping` + `payment` | `558,250.00` | `44.66%` | **`ok=True`** |
| **Attack 1A (Drops `shipping_cogs`)** | `product` + `fulfillment` + `payment` | `606,250.00` | `48.50%` (+3.84 pp) | **`ok=False`** |
| **Attack 1B (Product Cost Only)** | `product` only (drops all 3 `LEFT JOIN`s) | `710,000.00` | `56.80%` (+12.14 pp) | **`ok=False`** |

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in `--dry-run` mode to execute all six adversarial Break-It attacks against `data/bundles/acme_retail_v03/computations/gross-margin-period.md` using clean stdlib `types.SimpleNamespace` job records (and an ephemeral temporary copy for the `stale_after` overlay test).

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "04.4_fail_closed_break_it_adversarial_attestation",
  "all_six_attacks_defended": true,
  "attacks": {
    "1_dropped_cogs_left_join": {"ok": false},
    "2_staging_table_swap": {"ok": false},
    "3_extra_where_filter": {"ok": false},
    "4_spoofed_display_figure": {"ok": false},
    "5_comment_quote_semicolon_smuggling": {"all_smuggling_variants_blocked": true},
    "6_redos_100kb_and_stale_overlay": {
      "redos_100kb_blocked": true,
      "redos_elapsed_ms": 0.4,
      "stale_overlay_warning_present": true
    }
  }
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Execute all 6 Break-It adversarial attestation attacks offline
uv run python 04_attested_computations_and_runtime_verification/04.4_fail_closed_break_it_adversarial_attestation/demo.py --dry-run

# 2. Run the reference solution
uv run python 04_attested_computations_and_runtime_verification/04.4_fail_closed_break_it_adversarial_attestation/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `run_sql_drift_attacks(doc, bundle_root, contract_sql)` — execute Attacks 1, 2, and 3 (dropped COGS `LEFT JOIN`, staging table swap, extra `WHERE` clause) via `attest_sql_equality()` and verify all three return `ok=False`.
2. `run_spoof_and_smuggling_attacks(doc, bundle_root, contract_sql)` — execute Attack 4 (spoofed display figure) and Attack 5 (`#`/`--`/`/* */`/`\r`/triple-quote/`;` smuggling probes) and prove every case fails closed.
3. `run_redos_and_stale_overlay_attack(doc, bundle_root, contract_sql)` — execute Attack 6: measure wall-clock latency rejecting a `100 KB` ReDoS payload (`< 50 ms`, `ok=False`) and confirm a stale contract copy (`stale_after: "2025-01-01"`) sets `verdict.stale_warning`.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Operational Hardening Checklist

| Failure Mode | Anti-Pattern to Avoid | Fail-Closed Requirement |
| :--- | :--- | :--- |
| **Partial COGS silent inflation** | Allowing agents to "simplify" multi-table SQL | Reject any token difference from the sanctioned 4-component COGS contract |
| **Display-only hallucination** | Checking `job.query` without reading `job.result()` | Always compare authoritative `list(job.result())` rows to `receipt["result"]` |
| **Regex DoS on attester worker** | Running `re.sub(r"/\*.*?\*/", ...)` on uncapped SQL | Cap input at `64 KB` (`MAX_SQL_BYTES`) and scan with `O(n)` finite-state lexer |
| **Carriage-return comment bypass** | Splitting line comments only on `\n` | Treat both `\r` and `\n` as terminators for `--` and `#` comments |
| **Silent stale execution** | Suppressing `stale_after` checks when SQL passes | Always surface `verdict.stale_warning` alongside attested output |

## Key Takeaways

- Fail-closed attestation means **any** provenance mismatch, result discrepancy, syntax smuggling attempt, or oversize payload returns `ok=False` and suppresses the unattested figure.
- Testing all six Break-It attacks continuously in CI guarantees that parser refactors never quietly weaken COGS join enforcement or introduce ReDoS regressions.
- Attestation and freshness compose cleanly: a verified job on an expired contract still surfaces `stale_warning` so consumers know the business definition needs steward review.

## Adversarial Red-Team CI Checklist

1. **Regression-Test All 4 COGS Joins:** Maintain unit tests verifying that dropping `fulfillment_costs`, `shipping_costs`, or `payment_fees` — or converting `products` into a different table — always returns `ok=False`.
2. **Verify Result Row Equality Byte-for-Byte:** Never display an agent-formatted metric unless authoritative `list(job.result())` equals `receipt["result"]` exactly (blocking subtle rounding or figure spoofing).
3. **Fuzz Comment & Quote Terminators:** Include `-- ...\rDROP`, `# ...\n;`, unclosed `/*`, triple-quoted `'''`/`"""`, and backticked `` `proj.ds.INFORMATION_SCHEMA.TABLES` `` payloads in CI security suites.
4. **Benchmark Oversize Payload Latency:** Assert that a `100 KB` crafted SQL payload is rejected in `< 50 ms` via `MAX_SQL_BYTES = 65_536`, preventing worker thread starvation.
5. **Surface Stale Warnings Explicitly in UI/Agent Outputs:** When `verdict.ok is True` and `verdict.stale_warning` is non-empty, display the staleness banner alongside the certified figure so executives know the definition requires review.

## Self-Check Review Questions

1. **In Attack 4, BigQuery executed the exact sanctioned 4-component COGS query — why did `attest_sql_equality()` still return `ok=False`?**
   <details><summary>Answer</summary>Attestation checks both **provenance** (SQL, parameters, project, state) and **fidelity** (`list(job.result()) == receipt["result"]`). Claiming `0.5820` when BigQuery returned `0.4466` fails the fidelity check and suppresses the spoofed figure.</details>
2. **Why does Attack 6 reject a `100 KB` crafted SQL payload in well under `1 ms`?**
   <details><summary>Answer</summary>`tokenize_googlesql()` checks `len(sql.encode("utf-8")) > MAX_SQL_BYTES` (`65_536` bytes) in `O(1)` before entering the finite-state scanner, and uses zero backtracking regular expressions even below the cap.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF v0.3 Specification (`SPEC.md`) | [OKF v0.3 Specification](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Attested Computations Guide | [`skills/okf-generate/references/attested-computations.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md) |
| Acme Retail `gross-margin-period.md` | [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md) |
| OKF Trust Semantics Reference | [`skills/okf-consume/references/trust.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
