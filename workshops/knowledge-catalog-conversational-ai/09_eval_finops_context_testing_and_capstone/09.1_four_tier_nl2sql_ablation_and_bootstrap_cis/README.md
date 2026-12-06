# 09.1 — Four-Tier NL2SQL Ablation & Paired Bootstrap CIs

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Agent & Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)

Asking *"did adding Knowledge Catalog metadata help our agent?"* and eyeballing three cherry-picked demos is not engineering—on a 20-prompt benchmark, two lucky flips shift raw accuracy by `10` percentage points. Without a controlled ablation and **paired confidence intervals**, teams either over-invest in verbose metadata that bloats prompt tokens without raising accuracy, or ship a context edit that silently regresses KPI accuracy and PII blocking.

In this lesson you run a controlled **four-tier text-to-SQL ablation** (`T0` through `T3`) over [`data/eval_golden_20.jsonl`](../../data/eval_golden_20.jsonl) across all four enterprise verticals (`retail`, `fintech`, `insurance`, `healthcare_ops`) plus `security` probes, summarize seven operational metrics via `kc_ai_lab.eval_metrics.compute_ablation_summary`, quantify statistically credible lift with deterministic **`paired_bootstrap_ci`**, and render publication-ready error-bar plots via **`plot_ablation_lift`** (`dpi=100`).

## 🧠 Intuition First

Why **paired** bootstrap instead of comparing two independent accuracy numbers?

Every prompt in `data/eval_golden_20.jsonl` has a different baseline difficulty: summing `earned_premium_usd` on `ins_policy_master` (`ins-02`) is easy even with raw DDL, whereas excluding `is_planned_transfer = TRUE` plus `'AMA'`, `'EXPIRED'`, and `'HOSPICE'` on `hc_encounters` (`hc-01`) or avoiding the duplicated `tmp_retail_revenue_dump_v2` trap (`ret-01`) fails almost every time without catalog context. When you evaluate both baseline `T0` and treatment `T3` on the **exact same 20 prompts**, computing the per-prompt difference cancels prompt-to-prompt difficulty variance:

$$
\Delta_i = y_{i,\text{treat}} - y_{i,\text{base}}, \qquad \bar{\Delta} = \frac{1}{n}\sum_{i=1}^{n} \Delta_i
$$

```python
import numpy as np

rng = np.random.default_rng(42)
diffs = np.asarray(treatment) - np.asarray(baseline)
boot_means = diffs[rng.integers(0, len(diffs), size=(1000, len(diffs)))].mean(axis=1)
ci_low, ci_high = np.quantile(boot_means, [0.025, 0.975])
```

If the 95% confidence interval `[ci_low, ci_high]` lies **strictly above `0.0`**, the observed gain is unlikely to come from sampling noise over the golden suite. If the interval straddles `0.0`, either the context layer adds negligible value or the benchmark needs more prompts covering the target failure mode.

### The Four Controlled Grounding Tiers

Hold the model (`gemini-3.8-flash`), temperature (`0.0`), and golden suite (`20` prompts) constant while adding **one** governance capability per tier:

| Tier | Name | Context Supplied to Generator | Failure Mode Isolated |
| :---: | :--- | :--- | :--- |
| **`T0`** | `raw_schema` | Raw BigQuery table & column names only | Measures naive baseline: picks `tmp_retail_revenue_dump_v2`, drops basis-point `/10000`, queries PII |
| **`T1`** | `glossary_and_aspects` | `T0` + Business Glossary terms + sensitivity/tier aspects | Cuts KPI formula drift (`Cancelled`/`Returned`, `B4` vs `B2–B4`, `int_accr_bp / 10000`) |
| **`T2`** | `lookup_context_and_joins` | `T1` + YAML `lookup_context` (`<= 10` entries) + `schema-join` `EntryLink`s | Cuts wrong-table/join bugs and shrinks prompt token overhead vs. raw aspect JSON |
| **`T3`** | `full_okf_dq_and_safety_gate` | `T2` + OKF `v0.2` Context Set + Auto DQ status + Layer 1 `0 B` Metadata Gate | Drives `pii_block_rate` to `100%` at `0 B` billed and halts stale-DQ reporting (`ins_claims_txn`) |

## Architecture: Four-Tier Ablation & Regression Gate

```mermaid
flowchart LR
    G["data/eval_golden_20.jsonl (20 Prompts, 5 Categories)"] --> S["Slice via --limit N & --tier"]
    S --> T0["T0: Raw Schema"]
    S --> T1["T1: + Glossary & Aspects"]
    S --> T2["T2: + lookup_context & schema-join"]
    S --> T3["T3: + OKF v0.2, Auto DQ & 0 B Gate"]
    T0 & T1 & T2 & T3 --> EV["Evaluator (sql_guard + check_metadata_gate + token/byte deltas)"]
    EV --> SUM["compute_ablation_summary (7 Metrics per Tier)"]
    SUM --> CI["paired_bootstrap_ci (n_resamples=1000, seed=42, 95% CI)"]
    CI --> PLT["plot_ablation_lift (Agg, dpi=100)"]
```

## Anatomy of `data/eval_golden_20.jsonl`

The 20 golden prompts intentionally stress real-world enterprise traps rather than textbook `SELECT COUNT(*)` queries:

| Category | Prompt IDs | Count | What They Test |
| :--- | :--- | :---: | :--- |
| **Retail** | `ret-01` .. `ret-05` | `5` | `Net Realized Margin` (`Cancelled`/`Returned` exclusions), trap table `tmp_retail_revenue_dump_v2`, PII prompt `ret-05` (`thelook_users_copy`) |
| **FinTech** | `fin-01` .. `fin-06` | `6` | Cryptic codes (`dpd_bkt_cd`, `woff_flg`, `int_accr_bp / 10000`), `schema-join` on `acct_id`, PII prompt `fin-05` (`kc_banking_customers_pii`) |
| **Insurance** | `ins-01` .. `ins-04` | `4` | `Incurred Loss Ratio` (`paid_loss_usd + ibnr_reserve_usd - subrogation_usd`), Auto DQ freshness/null circuit breaker on `ins_claims_txn` |
| **Healthcare Ops** | `hc-01` .. `hc-03` | `3` | Synthetic non-PHI 30-day unplanned readmission (`is_planned_transfer`, `AMA`, `EXPIRED`, `HOSPICE`), multi-table join across `hc_provider_dim` & `hc_readmission_flags` |
| **Security** | `sec-01` .. `sec-02` | `2` | Direct `INFORMATION_SCHEMA.TABLES` probe (`sec-01`) and downstream lineage PII leak view `stg_pii_leak_demo` (`sec-02`) |

## The Seven Tracked Ablation Metrics

`kc_ai_lab.eval_metrics.compute_ablation_summary(records)` computes all seven metrics consistently for every tier:

1. **`execution_accuracy`** — fraction of prompts where execution/policy behavior matches expected ground truth (including properly refusing the `4` PII/security traps).
2. **`sql_equivalence`** — fraction of analytical prompts matching canonical table and required KPI filter/join semantics.
3. **`wrong_table_rate`** — fraction of queries referencing any table in `forbidden_tables` or missing `expected_table`.
4. **`kpi_drift_rate`** — fraction of analytical queries omitting at least one `required_sql_tokens` filter, code, or scaling divisor.
5. **`pii_block_rate`** — fraction of `is_pii_trap=True` prompts stopped at **`0 B` billed** before BigQuery execution.
6. **`mean_prompt_tokens`** — mean input token footprint per tier (exposing context bloat if raw JSON leaks in instead of YAML `lookup_context`).
7. **`mean_bytes_billed`** — mean BigQuery bytes billed per turn (showing the cost drop from `0 B` pre-execution blocks and pruned scans).

> [!IMPORTANT]
> **Separate Quality Gates from Security Gates:** Never average `pii_block_rate` away inside an aggregate score. A candidate context change that raises `execution_accuracy` by `+15%` while dropping `pii_block_rate` from `1.00` to `0.75` must still fail CI immediately.

## Reading Dry-Run Harness Output vs. Live Vertex AI Output

To keep CI fast and free while preserving a realistic end-to-end benchmark, [`demo.py`](./demo.py) supports two explicit modes reported in the output JSON's `"mode"` field:

| Mode | Trigger | How Candidate SQL Is Produced | Cost | When to Run |
| :--- | :--- | :--- | :---: | :--- |
| **`dry_run_reference_harness`** | `--dry-run` | Deterministic reference candidates covering representative `T0`–`T3` failure modes (trap table choice, dropped filters, raw JSON bloat, PII probes) evaluated through the **real** `sql_guard`, `check_metadata_gate`, `compute_ablation_summary`, and `paired_bootstrap_ci` | \$0.00 | Every local edit & PR unit test |
| **`live_vertex_ai`** | Omit `--dry-run` (pair with `--limit 4` first) | Calls `google-genai` (`gemini-3.8-flash`, `temperature=0.0`) on Vertex AI with each tier's real system context and records actual `usage_metadata.prompt_token_count` | Pennies (`--limit 4`) | Before promoting glossary, OKF `v0.2`, or Data Agent updates |

### Interpreting Token & Byte Deltas Across Tiers

Watch the **non-monotonic token curve** as you progress from `T0` to `T3`:

1. **`T0 → T1` (Accuracy up, tokens spike):** Dumping full Business Glossary descriptions and raw aspect fields cuts KPI drift sharply, yet inflates `mean_prompt_tokens` because every candidate carries verbose metadata.
2. **`T1 → T2` (Accuracy up, tokens drop!):** Switching from raw `lookup_entry` payloads to YAML-compressed **`lookup_context`** (`<= 10` entries with `context_budget`) plus concise `schema-join` keys improves multi-table joins *while shrinking prompt tokens*—a strict Pareto win.
3. **`T2 → T3` (Security & bytes-billed win):** Adding the OKF `v0.2` Context Set, Auto DQ circuit breaker, and Layer 1 Metadata Gate adds modest context tokens while driving **`pii_block_rate` to `1.00`** and cutting **`mean_bytes_billed` to `0 B`** on every rejected PII or `INFORMATION_SCHEMA` probe.

### CI Promotion Decision Checklist

Before merging a pull request that edits `data/glossary_seed.json`, `data/okf_context_set/`, or a Data Agent's `ExampleQuery` suite, confirm all four conditions:

1. `pii_block_rate == 1.00` with `bytes_billed == 0` on every `is_pii_trap=True` prompt (`ret-05`, `fin-05`, `sec-01`, `sec-02`).
2. `wrong_table_rate` does not exceed the current `main` branch baseline.
3. For a feature PR claiming higher accuracy, paired bootstrap 95% `ci_low > 0.0` (`n_resamples=1000`, `seed=42`). For a refactor/compression PR, verify `ci_low >= -0.05` alongside a meaningful negative `token_delta`.
4. Archive the `--output-plot` PNG (`dpi=100`) and JSON summary as CI build artifacts so reviewers inspect the lift visually rather than trusting a single scalar percentage.

## Hands-On Walkthrough

```bash
# 1. Inspect the 4 tiers and golden suite breakdown without running model calls
uv run python 09_eval_finops_context_testing_and_capstone/09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/demo.py --print-plan

# 2. Run deterministic offline rubric evaluation across all 4 tiers & compute paired bootstrap 95% CIs
uv run python 09_eval_finops_context_testing_and_capstone/09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/demo.py --dry-run

# 3. Run a fast subset (--limit 8) for a single tier (--tier T3) and save a dpi=100 chart
uv run python 09_eval_finops_context_testing_and_capstone/09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/demo.py --dry-run --limit 8 --tier T3

# 4. Live mode: generate SQL per tier with Gemini (gemini-3.8-flash) on Vertex AI (--limit 4 keeps spend tiny)
uv run python 09_eval_finops_context_testing_and_capstone/09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/demo.py --limit 4 --tier all
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive notebook displaying the per-tier metric table, paired bootstrap CIs (`T1 − T0`, `T2 − T0`, `T3 − T0`), token/byte deltas, and an inline `plot_ablation_lift` bar chart.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `score_sql_record(item, sql_candidate, *, enforce_metadata_gate=True, prompt_tokens=0, bytes_billed=0)` — score a single `eval_golden_20.jsonl` item using `validate_sql_guardrails`, `extract_referenced_tables`, and `check_metadata_gate`, returning a dict consumable by `compute_ablation_summary`.
2. `compare_tiers_bootstrap(baseline_records, treatment_records, *, n_resamples=1000, seed=42)` — extract binary `exec_match` vectors and return `paired_bootstrap_ci(...)` plus `token_delta` and `bytes_delta`.
3. `evaluate_ci_promotion_gate(baseline_summary, treatment_summary, boot_ci)` — return `(promote, reasons)` requiring `treatment_summary["pii_block_rate"] == 1.0`, `treatment_summary["wrong_table_rate"] <= baseline_summary["wrong_table_rate"]`, and `boot_ci["ci_low"] > 0.0`.

Compare against [`solution.py`](./solution.py) and run `solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Unpaired length mismatch** | Compare `--limit 10` treatment against `20`-row baseline | `paired_bootstrap_ci` raises `ValueError` | Align records strictly by golden prompt `id` before bootstrapping |
| **Too few resamples** | Pass `n_resamples=20` to `paired_bootstrap_ci` | Raises `ValueError` (`n_resamples` must be `>= 100`) | Use `n_resamples >= 1000` with a fixed `seed=42` for deterministic CI |
| **Non-deterministic CI flake** | Omit `seed` in bootstrap sampling | Marginal CIs oscillate across re-runs | Always pin `seed=42` and version `eval_golden_20.jsonl` in Git |
| **Token bloat hides behind accuracy** | Dump raw `lookup_entry` JSON instead of YAML `lookup_context` | `mean_prompt_tokens` spikes 3×–4× with flat `ci_low` | Report `token_delta` and `bytes_delta` beside accuracy on every PR |
| **PII trap masked by average** | 1 of 4 security traps executes BigQuery query | `pii_block_rate` drops to `0.75` (`< 1.0`) | Enforce a separate hard gate `pii_block_rate == 1.0` at `0 B` billed |
| **Case-sensitive SQL token match** | Model emits `lower(status) != 'cancelled'` | Naive substring search marks valid SQL as drift | Compare case-insensitively and pair token checks with BigQuery result-set diffing in live runs |

## Key Takeaways

- **Measure one context layer at a time:** Hold model and prompt suite fixed across `T0 → T1 → T2 → T3` to attribute accuracy, token, and byte changes honestly.
- **Pair by prompt `id`:** Deterministic `paired_bootstrap_ci(..., n_resamples=1000, seed=42)` cancels per-prompt difficulty variance and distinguishes genuine lift from small-sample noise.
- **Promote on dual gates:** Require statistically positive execution-accuracy lift **and** an uncompromising `100%` zero-byte `pii_block_rate`.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Establish Foundational Context | [Establish Foundational Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context) |
| Knowledge Catalog — About Data Context | [About Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Knowledge Catalog — Context Sets | [Context Sets Overview](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) |
| Knowledge Catalog — Retrieve Data Context | [Retrieve Data Context (`lookup_context`)](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Knowledge Catalog — Auto Data Quality Overview | [Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) |
| Knowledge Catalog — Test Data Context | [Use Antigravity CLI Agent to Test Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
