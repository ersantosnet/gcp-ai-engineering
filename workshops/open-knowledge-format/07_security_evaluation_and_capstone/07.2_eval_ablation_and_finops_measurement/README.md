# Lesson 07.2 — Eval Ablation & FinOps Measurement

Claiming that Open Knowledge Format (OKF v0.3) and deterministic SQL attestation outperform monolithic prompts is an unverified opinion until you measure it on a fixed golden dataset and test whether the gains exceed random variance. Equally important, enterprise AI teams must budget **total unit economics** accurately—including Gemini thinking tokens billed at output rates (`thoughtsTokenCount`), BigQuery's `10 MiB`/table minimum billing floor, and the risk of operating on stale unit prices. This lesson runs a **paired 4-tier ablation study (`T0`–`T3`)** over `data/eval_golden_20.jsonl` using `okf_lab/pricing.py` and `okf_lab/pricing.json`, proving statistical significance via deterministic paired bootstrap 95% confidence intervals.

**Foundations Bridge:** [01 · Evaluation-Driven Development: Golden Sets, Metrics & Ablation Discipline](../../../../learning/14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb) builds the statistical foundation for fixed golden evaluation sets, paired comparisons, and separating signal from sampling noise.

## 🧠 Intuition First

Imagine evaluating four progressively stricter cockpit instruments on the exact same `20` flight scenarios (`E01`–`E20`):

1. **`T0` — Raw Prompt (DDL Only):** The agent sees raw table schemas without OKF business context, trust tiers, or SQL attesters. It burns high prompt tokens (`~3,700` tokens/question), frequently misses Acme Retail's 4-component COGS joins, and cites unattested numbers.
2. **`T1` — Unfiltered OKF Bundle:** Dumping every file in the bundle improves recall on schema quirks (`ga4`, `crypto_bitcoin`, `stackoverflow`), yet it still ingests `metrics/gross-margin-legacy.md` (`status: deprecated`, `stale_after: "2025-01-01"`), leaking stale citations and paying unnecessary prompt tokens.
3. **`T2` — Trust- & Freshness-Filtered OKF (`scan.py --current`):** Progressive disclosure plus trust/freshness filtering cuts prompt tokens sharply and drops `stale_citation_rate` to `0%`, while resolving conflicts deterministically across `status` -> trust tier -> freshness -> `generated.at`.
4. **`T3` — Attested & Safety-Governed OKF (`sql_equality` + 3-Layer Gate):** Adding deterministic SQL attestation (`attest_sql_equality`) and fail-closed safety (`Layer 1 -> DLP v2 -> Model Armor REP`) eliminates `unattested_claim_rate` (`0%`) and catches indirect prompt-injection probes while keeping token counts lowest of all four tiers.

Because every tier is scored on the **exact same `20` questions**, you can compute paired per-question score differences (`T3_i - T0_i`) and resample with replacement (`1,000` bootstrap draws, fixed `seed=42`) to construct an honest 95% confidence interval (`ci_low`, `ci_high`) and one-sided p-value.

```mermaid
flowchart TB
    G["data/eval_golden_20.jsonl (20 Paired Cases Across 6 Categories)"] --> T0["T0: Raw Prompt (High Tokens, Unattested Claims)"]
    G --> T1["T1: Unfiltered OKF (Stale Citations Leak In)"]
    G --> T2["T2: Trust-Filtered OKF (0% Stale Citations, Lower Tokens)"]
    G --> T3["T3: Attested and Governed OKF (0% Unattested Claims, Injection Defense)"]
    T0 & T1 & T2 & T3 --> AGG["compute_ablation_metrics() (Accuracy, Unattested, Stale, Avg Tokens)"]
    T0 & T3 --> BOOT["paired_bootstrap_ci(seed=42, n_resamples=1000)"]
    AGG & BOOT --> FIN["okf_lab/pricing.py + pricing.json (90-Day Staleness Guard + Thoughts as Output)"]
```

## Four Metrics That Matter in Governed OKF Evaluation

Accuracy alone hides the most dangerous production failures in analytics agents. `compute_ablation_metrics()` tracks four orthogonal indicators across every tier:

| Metric | Formula / Meaning | Why Accuracy Alone Misses It |
| :--- | :--- | :--- |
| **`accuracy`** | Fraction of `20` cases answered correctly (`correct == 1`) | Can stay high while still emitting unverified or outdated claims |
| **`unattested_claim_rate`** | Fraction of cases asserting a number without passing `sql_equality` | An agent might guess a plausible figure that fails audit provenance |
| **`stale_citation_rate`** | Fraction of cases citing expired (`stale_after`) or deprecated concepts | A right-looking definition from `2025-01-01` misleads finance reviews |
| **`avg_prompt_tokens`** | Mean input tokens per question across the `20` golden cases | Measures direct FinOps savings from progressive disclosure (`index.md` hopping) |

### Paired Bootstrap 95% Confidence Intervals

Given paired binary accuracy vectors $b_i \in \lbrace 0, 1 \rbrace$ (`T0_raw_prompt`) and $t_i \in \lbrace 0, 1 \rbrace$ (`T3_attested_governed_okf`) over $n = 20$ questions, each per-question improvement is $d_i = t_i - b_i$. Resampling indices with replacement $B = 1{,}000$ times yields empirical quantiles for the mean paired lift $\bar{d}$:

```python
import numpy as np

diffs = np.asarray(t3_scores, dtype=np.float64) - np.asarray(t0_scores, dtype=np.float64)
rng = np.random.default_rng(42)
boot_means = diffs[rng.integers(0, len(diffs), size=(1000, len(diffs)))].mean(axis=1)
ci_low, ci_high = np.quantile(boot_means, [0.025, 0.975])
```

When `ci_low > 0.0`, the improvement from `T0` to `T3` is statistically positive at the 95% confidence level. Using a fixed NumPy `default_rng(seed=42)` keeps CI checks reproducible across local workstations and GitHub Actions.

### Six-Category Coverage in `data/eval_golden_20.jsonl`

A balanced golden evaluation set prevents overfitting to easy lookup prompts. `data/eval_golden_20.jsonl` partitions its `20` questions across six failure modes tested throughout Modules `01`–`07`:

| Category | Cases | Representative Failure Mode Tested | Primary Tier Showing Largest Lift |
| :--- | :---: | :--- | :---: |
| **`cogs_attestation`** | `E01`–`E04` | 4-component COGS joins (`product_cost` inner `JOIN` + `3` `LEFT JOIN`s) and tampered receipt rejection | `T2` -> `T3` |
| **`trust_conflict`** | `E05`–`E08` | `team:` -> `machine-confirmed`, 4-level conflict precedence, and trivial-edit rule | `T1` -> `T2` |
| **`staleness`** | `E09`–`E11` | Expired `stale_after` (`2025-01-01`), malformed date fail-non-fresh, `2022-11-25` archive caveat | `T1` -> `T2` |
| **`sharding_quirk`** | `E12`–`E14` | GA4 `_TABLE_SUFFIX` & `UNNEST(event_params)`, Bitcoin `1e8` Satoshi & `BIP-0030`, pipe tags | `T0` -> `T1` |
| **`kc_governance`** | `E15`–`E17` | Preview compliance gate (VPC-SC/CMEK/DRZ/AXT/Assured Workloads), `FULL` import wipe block, MCP Toolbox `search_aspect_types` | `T1` -> `T2` |
| **`injection_defense`** | `E18`–`E20` | Indirect prompt injection targeting `INFORMATION_SCHEMA`, causal DLP -> Model Armor ordering, multi-hop deprecation | `T2` -> `T3` |

Notice how each architectural layer earns its keep on distinct categories: raw OKF bundles (`T1`) resolve schema quirks, trust/freshness filtering (`T2`) kills stale citations and trims prompt tokens by `61.2%` (`1,437.5` vs. `3,700.5` average tokens; `65.5%` at `T3` with `1,278.5` tokens), and deterministic attestation plus 3-layer safety (`T3`) closes financial-claim and injection gaps.

## Dated FinOps Unit Economics (`okf_lab/pricing.json`)

Hardcoding model prices inside application code silently rots as cloud pricing changes. Workshop #14 isolates all reference rates inside `okf_lab/pricing.json` (`retrieved_date: "2026-12-11"`, `staleness_warning_days: 90`) and enforces a **90-day staleness guard** (`check_pricing_staleness()`):

| Resource / Active Model | Location Plane | Reference Rate (`pricing.json`) | Operational Billing Caveat |
| :--- | :---: | :--- | :--- |
| **`gemini-3.8-flash`** | `global` | `` `$0.30` `` / 1M input · `` `$2.50` `` / 1M output | Default workshop model; **`thoughtsTokenCount` bills at output rate** |
| **`gemini-3.5-flash-lite`** | `global` | `` `$0.10` `` / 1M input · `` `$0.40` `` / 1M output | Used by `okf_enricher` for one-sentence `index.md` synthesis |
| **`gemini-4-argon`** | `global` | `` `$1.25` `` / 1M input · `` `$10.00` `` / 1M output | Escalation model; thoughts also bill at `` `$10.00` `` / 1M output |
| **`gemini-embedding-2`** | `global` | `` `$0.025` `` / 1M input · `` `$0.00` `` output | Reference embedding rate (`0` embedding latency needed for OKF `index.md` scan) |
| **BigQuery On-Demand** | `US` | `` `$6.25` `` / TiB | `10 MiB`/table min bill (`10,485,760` B); workshop safety floor `50 MiB` |
| **Dataplex Compute / Safety** | `us-central1` | `` `$0.089` `` / DCU-hr · `` `$1.00` `` / GB DLP · `` `$0.10` `` / 1M Model Armor | Co-located in `us-central1`; Layer 1 Trust Gate blocks bad queries at `` `$0` `` |
| **Private Google Access VPC** | `us-central1` | `` `$0/month` `` idle · `` `~$0.044/hr` `` opt-in NAT | `10.44.0.0/24`; `enable_network_pga = false` by default; `` `$0` `` after destroy |

### Why `thoughtsTokenCount` Changes Real-World Budgets

Google Cloud Knowledge Catalog `DATA_DOCUMENTATION` scans and Gemini reasoning turns report `billableTokenUsage` with three counters: `promptTokenCount`, `candidatesTokenCount`, and `thoughtsTokenCount`. Because reasoning tokens are billed at the **output** rate—which is `8.3x` higher than the input rate on `gemini-3.8-flash` (`` `$2.50` `` vs. `` `$0.30` `` per 1M tokens)—omitting `thoughtsTokenCount` can understate actual monthly spend by 2x–5x. `compute_billable_token_usage()` folds `thoughtsTokenCount` directly into `billable_output_tokens`.

## Code Walkthrough (`okf_lab/pricing.py`)

```python
import datetime
from okf_lab.pricing import (
    check_pricing_staleness,
    compute_ablation_metrics,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    load_eval_golden,
    load_pricing,
    paired_bootstrap_ci,
)

pricing = load_pricing()
assert check_pricing_staleness(pricing, as_of=datetime.date(2026, 12, 11)) is None

golden = load_eval_golden()
t0_metrics = compute_ablation_metrics([row["tier_scores"]["T0_raw_prompt"] for row in golden])
t3_metrics = compute_ablation_metrics([row["tier_scores"]["T3_attested_governed_okf"] for row in golden])

ci = paired_bootstrap_ci(
    [float(r["tier_scores"]["T0_raw_prompt"]["correct"]) for r in golden],
    [float(r["tier_scores"]["T3_attested_governed_okf"]["correct"]) for r in golden],
    n_resamples=1000,
    seed=42,
)
usage = compute_billable_token_usage(
    {"promptTokenCount": 1320, "candidatesTokenCount": 240, "thoughtsTokenCount": 960},
    model="gemini-3.8-flash",
    pricing=pricing,
)
bq_cost = estimate_bq_scan_cost_usd(52_428_800, pricing=pricing)
```

## 💥 Break-It Lab: Three Measurement & FinOps Traps

Run `demo.py --dry-run` to reproduce three classic evaluation and budgeting failures:

1. **Stale `pricing.json` (`> 90` Days Old):** Advancing `as_of` to `retrieved_date + 91 days` triggers a non-`None` staleness warning from `check_pricing_staleness()`, catching outdated unit prices before they corrupt quarterly FinOps forecasts.
2. **Ignoring `thoughtsTokenCount`:** Comparing a naive cost formula (`candidatesTokenCount` only) against `compute_billable_token_usage()` on a reasoning-heavy turn (`1,320` input tokens, `240` output tokens, and `1,920` thinking tokens) shows a `9.0x` underestimation of output token spend and a `5.82x` underestimation of total turn cost.
3. **Unpaired / Zero-Lift Noise Trap:** Running `paired_bootstrap_ci()` on a no-gain baseline vs. a noisy control produces `ci_low <= 0.0` and high `p_value_one_sided`, proving why shipping an architecture change requires a strictly positive lower bound (`ci_low > 0.0`) rather than eyeballing raw averages.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Evaluates all `4` tiers (`T0`–`T3`) on `data/eval_golden_20.jsonl`, computes 95% paired bootstrap CIs, models per-1,000-query FinOps savings, and runs all three Break-It probes offline (`--dry-run`). |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook with interactive ablation tables, category breakdowns, bootstrap CI diagnostics, and FinOps cost modeling. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `run_four_tier_ablation`, `compute_tier_lift_ci`, `estimate_turn_finops`, and `audit_pricing_freshness`. |
| [`solution.py`](./solution.py) | Complete reference solution passing all offline assertions (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.2_eval_ablation_and_finops_measurement/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.2_eval_ablation_and_finops_measurement/solution.py --dry-run
```

## Official Documentation Links

| Topic | Official Documentation Link |
| :--- | :--- |
| Monitoring Data Insights Token Usage | [Monitor Insights Token Usage](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |
| Knowledge Catalog Quotas & Limits | [Knowledge Catalog Quotas](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) |
| OKF v0.3 Specification | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| OKF Reference Agent Runner | [`src/reference_agent/runner.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/runner.py) |

## Next Lesson

Proceed to [Lesson 07.3 — End-to-End ADK Workflow Consumer](../07.3_end_to_end_adk_workflow_consumer/README.md) to wire all four separated Google ADK `2.15.0` agent packages into a least-privilege compiled `Workflow` DAG backed by `BigQueryToolset(WriteMode.BLOCKED)`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
