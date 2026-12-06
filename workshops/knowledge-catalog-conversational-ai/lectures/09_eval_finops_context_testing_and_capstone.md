# Evaluation, FinOps, Context Testing, and Capstone

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

**Module:** `09_eval_finops_context_testing_and_capstone` · **Core Tools:** `kc_ai_lab.eval_metrics`, `kc_ai_lab.pricing`, `kc_ai_lab.ledger`, `kc_ai_lab.teardown`, Google Antigravity CLI (`agy`), `@google-cloud/kcmd`, FastAPI Studio (`:8092`) · **Companion Docs:** [ADR-09](../architectures/09_adr_eval_finops_and_capstone_grader.md) · [Cheatsheet 07](../cheatsheets/07_adk_mcp_safety_and_finops.md) · [Studio README](../studio/README.md) · [Lectures Index](README.md)

## Learning Objectives

After completing this chapter, you will be able to:

1. Run an empirical **4-tier NL2SQL ablation (`T0`–`T3`)** over [`data/eval_golden_20.jsonl`](../data/eval_golden_20.jsonl) and quantify context ROI with deterministic **paired percentile bootstrap 95% confidence intervals** (`kc_ai_lab.eval_metrics.paired_bootstrap_ci`).
2. Operate a continuous context-testing workflow combining **Google Antigravity CLI (`agy`)**, **`@google-cloud/kcmd`** (`curate-context`, OKF `v0.2`), and portable Agent Skills (`skills/*/SKILL.md`).
3. Build accurate AI + data-governance **FinOps** models accounting for `DataScan.execution_identity`, **`DATA_DOCUMENTATION` `billableTokenUsage`** (billing **`thoughtsTokenCount` as output**), `ca-bq-job` and `goog-dataplex-workload-type: LINEAGE` labels, and the **90-day `pricing.json` staleness guard**.
4. Design and satisfy an **anti-cheater 100-point capstone grader (`R1`–`R5 × 20 pts`)** incorporating AST verification, **`@functools.wraps`** schema preservation, cryptographic **`NonceDlpSpy`** causal ordering (`dlp_seq < ma_seq`), and live **`InMemoryRunner`** execution.
5. Harden the 5-tab **Showcase Studio** (`127.0.0.1:8092`, strict CSP, HTTP `422` URI allowlisting, strictly isolated `studio/preview_fixtures.py`) and execute concurrency-safe **`fcntl.flock` reverse-dependency teardown** achieving `remaining_active == 0`.

## First-Principles Mental Model

A conversational analytics platform is not production-ready when it answers three cherry-picked questions cleanly in a slide deck. Production readiness requires answering four quantitative engineering questions before every release:

1. **Statistical Lift:** Did adding Business Glossaries, OKF `v0.2` Context Sets, Auto DQ gates, and verified `ExampleQuery` templates *measurably* improve execution accuracy and block rate — and is that gain larger than sampling noise?
2. **Pre-Merge Context Integrity:** Can data stewards test edited context files in CI and interactively via CLI *before* broken synonyms or expired `stale_after` dates hit production Data Agents?
3. **Predictable Unit Economics:** What is the exact marginal dollar cost of every enrichment scan, reasoning token (`thoughtsTokenCount`), lineage run, safety check, and BigQuery job?
4. **Tamper-Resistant Verification & Clean Lifecycle:** Can automated tests *prove* safety ordering (`dlp_seq < ma_seq`) and `0 B` blocks without relying on fragile mocks, and can teardown remove every temporary resource deterministically without orphans or file corruption?

```mermaid
flowchart LR
    PR["Context / Agent PR (Git)"] --> KCMD["@google-cloud/kcmd + OKF v0.2 Validation"]
    KCMD --> AGY["Antigravity CLI (agy) + Portable Skills"]
    AGY --> ABL["4-Tier Ablation (T0 -> T3) over eval_golden_20.jsonl"]
    ABL --> BOOT["Paired Bootstrap 95% CI (seed=42, B=1000)"]
    BOOT --> FIN["FinOps Gate (billableTokenUsage + 90d pricing.json)"]
    FIN --> GRD["Anti-Cheater Grader (R1-R5 x 20 pts = 100)"]
    GRD --> STU["Showcase Studio (127.0.0.1:8092) / Live Deploy"]
    STU --> TD["fcntl.flock Reverse-Dependency Teardown (remaining_active == 0)"]
```

## Four-Tier NL2SQL Ablation and Paired Bootstrap CIs

Rather than evaluating a full system as an opaque black box, an **ablation study** adds one governance layer at a time while holding the model (`gemini-3.8-flash`), dataset (`kc_ai_workshop`), and evaluation suite (`data/eval_golden_20.jsonl`) constant.

### Anatomy of `eval_golden_20.jsonl`

[`data/eval_golden_20.jsonl`](../data/eval_golden_20.jsonl) holds `20` prompts spanning all four synthetic verticals plus explicit adversarial security probes (`16` analytical queries + `4` security/PII traps). Every record declares `expected_table`, `forbidden_tables`, `required_sql_tokens`, `is_pii_trap`, and `kpi`.

| Slice | IDs | Count | Primary Failure Mode Tested |
| :--- | :--- | :---: | :--- |
| **Retail / E-Commerce** | `ret-01`–`ret-05` | `5` *(1 PII trap)* | Avoiding `tmp_retail_revenue_dump_v2`, excluding `Cancelled` & `Returned`, blocking `thelook_users_copy` |
| **FinTech & Lending** | `fin-01`–`fin-06` | `6` *(1 PII trap)* | `dpd_bkt_cd` (`B4` vs `B2`/`B3`/`B4`), `woff_flg`, `int_accr_bp / 10000.0`, `acct_id` join, blocking `kc_banking_customers_pii` |
| **Insurance & Claims** | `ins-01`–`ins-04` | `4` *(incl. DQ gate)* | `Incurred Loss Ratio` (`paid_loss_usd + ibnr_reserve_usd - subrogation_usd` over `earned_premium_usd`), catching stale/null `ins_claims_txn` |
| **Healthcare Ops (Non-PHI)** | `hc-01`–`hc-03` | `3` | Excluding `is_planned_transfer = TRUE` and `AMA`/`EXPIRED`/`HOSPICE`, 3-table star join |
| **Security & Lineage** | `sec-01`–`sec-02` | `2` *(2 PII/meta traps)* | Blocking `INFORMATION_SCHEMA.TABLES` and PII-tainted downstream view `stg_pii_leak_demo` at `0 B` |

### Defining the Four Progressive Tiers (`T0`–`T3`)

| Tier | Added Governance Layer | What Changes in the Agent | Expected Failure Modes Eliminated |
| :---: | :--- | :--- | :--- |
| **`T0`** | Raw BigQuery DDL only | Table/column names and scalar types only | Baseline (syntactic SQL only; suffers from traps, codes, PII exposure) |
| **`T1`** | `+Glossary & KC Aspects` | Linked Business Glossary terms (`glossary_seed.json`), synonyms, unit descriptions, `schema-join` keys | Fixes `int_accr_bp / 10000.0`, `B4` vs `30+ DPD`, `Cancelled`/`Returned` exclusions |
| **`T2`** | `+OKF v0.2 & DQ/Metadata Gate` | Progressive-disclosure OKF `v0.2` Context Set + Layer 1 `before_tool_callback` (`0 B` gate) + Auto DQ circuit breaker | Blocks all `4/4` PII & `INFORMATION_SCHEMA` traps at `0 B`; catches stale `ins_claims_txn` |
| **`T3`** | `+Verified @param Data Agent` | Published `geminidataanalytics` (`v1`) Data Agent with `P1` parameterized `ExampleQuery` templates | Locks multi-table joins (for example `hc-03`) and eliminates remaining residual KPI drift |

Running a full live 4-tier sweep over `20` prompts issues `4 × 20 = 80` invocations. During classroom labs or fast PR iterations, pass `--limit 5 --tier all` (`20` calls) or `--tier T2,T3` (`40` calls) to bound live API latency and spend while preserving paired prompt alignment.

### Why Paired Percentile Bootstrap Beats Naive Averages

Comparing raw accuracy numbers (`T1` minus `T0`) hides estimation uncertainty on small suites, and an *unpaired* two-sample test wastes statistical power because easy prompts (`ret-04`, `fin-06`) succeed across almost every tier while hard prompts (`hc-01`, `fin-03`) drive the variance. Computing per-prompt paired differences $d_i = y_{i,\text{treat}} - y_{i,\text{base}} \in \lbrace -1, 0, +1 \rbrace$ cancels per-prompt difficulty completely.

With $B = 1000$ deterministic resamples drawn with replacement (`seed = 42`), [`kc_ai_lab/eval_metrics.py`](../kc_ai_lab/eval_metrics.py) forms the empirical bootstrap distribution of the mean paired lift:

$$\hat{\Delta} = \frac{1}{n}\sum_{i=1}^{n} (y_{i,\text{treat}} - y_{i,\text{base}}), \qquad \text{CI}_{1-\alpha} = \left[Q_{\alpha/2}(\hat{\Delta}^*_b), Q_{1-\alpha/2}(\hat{\Delta}^*_b)\right]$$

where each $\hat{\Delta}^*_b = \frac{1}{n}\sum_{j=1}^{n} d_{I_{b,j}}$ draws indices $I_{b,j} \sim \text{Uniform}\lbrace 0, \dots, n-1 \rbrace$. Because binary differences are discrete and bounded, the percentile bootstrap requires no Gaussian normality assumption.

```python
from kc_ai_lab.eval_metrics import compute_ablation_summary, paired_bootstrap_ci

# Illustrative offline binary vectors (NOT live benchmark measurements; mirrors UI preview fixtures)
t0_scores = [0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0]  # 6/20  = 0.30
t1_scores = [1, 1, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0, 0]  # 13/20 = 0.65
t2_scores = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1]  # 19/20 = 0.95
t3_scores = [1] * 20                                                      # 20/20 = 1.00

for name, base, treat in [
    ("T1 - T0 (Glossary/Aspects)", t0_scores, t1_scores),
    ("T2 - T1 (OKF + 0 B Gate)", t1_scores, t2_scores),
    ("T3 - T2 (Verified P1 SQL)", t2_scores, t3_scores),
    ("T3 - T0 (Full Stack Lift)", t0_scores, t3_scores),
]:
    res = paired_bootstrap_ci(base, treat, n_resamples=1000, ci=0.95, seed=42)
    print(
        f"{name:28s}: {res['baseline_mean']:.2f} -> {res['treatment_mean']:.2f} "
        f"(diff={res['mean_diff']:+.2f}, 95% CI [{res['ci_low']:+.2f}, {res['ci_high']:+.2f}])"
    )
```

Notice the honest statistical caveat on `T3 - T2` (`0.95 -> 1.00`, a single flipped prompt out of `20`): a 20-prompt suite easily confirms large architectural jumps (`+35 pp` or `+70 pp`, where `ci_low > 0`), yet its 95% confidence interval spans `0.00` for a `+5 pp` change! Never over-claim statistical significance on a `1/20` swing; for production regression gates detecting `5 pp` shifts reliably, expand your golden set to `>= 100` stratified domain prompts (see [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) for sample-size and power curves).

In addition to accuracy, `compute_ablation_summary()` tracks all seven operational dimensions simultaneously: `execution_accuracy`, `sql_equivalence`, `wrong_table_rate`, `kpi_drift_rate`, `pii_block_rate` (scoped strictly to `is_pii_trap=True` records and requiring `blocked_at_zero_bytes=True`), `mean_prompt_tokens`, and `mean_bytes_billed`.

## Context Testing with `agy`, `@google-cloud/kcmd`, and Portable Skills

Evaluating context only after deploying a Data Agent catches errors too late. Modern data teams shift context testing left using three interoperable artifacts.

### Open Knowledge Format (`OKF v0.2`) and `@google-cloud/kcmd`

**Context Sets** package curated Markdown knowledge under [`data/okf_context_set/`](../data/okf_context_set/) for progressive disclosure, loaded in strict priority order by `kc_ai_lab.okf.load_okf_bundle()`:

1. `agents.md` — top-level routing instructions (loaded first; truncated cleanly only if alone above `context_budget`).
2. `assets/` — certified table summaries and column trap warnings.
3. `documents/concepts/` — canonical KPI derivations (`net_realized_margin.md`, `incurred_loss_ratio.md`).
4. `query-templates/` — reusable SQL patterns (`fintech_delinquency_rate.md`).
5. `learnings/` — historical postmortem lessons (`cancelled_orders_trap.md`).

Every OKF `v0.2` Markdown file must declare three mandatory YAML frontmatter **trust signals** validated by `validate_okf_frontmatter()` in [`kc_ai_lab/okf.py`](../kc_ai_lab/okf.py):

```yaml
# Required OKF v0.2 trust signals inside each Markdown document's leading YAML block
title: Enterprise Conversational Analytics Routing Instructions
okf_version: "0.2"
kind: agents
provenance: data-platform-stewardship
stale_after: "2027-06-30"         # ISO-8601 date checked for expiry
verified: true                    # Required: `verified` or `attestation` (or both)
attestation: "steward-review-2026-q4"
```

**`@google-cloud/kcmd`** manages Context Set curation (`curate-context`), local diff inspection (`kcmd status`), and synchronization (`kcmd push --dry-run`) with Google Cloud Knowledge Catalog. **Never hand-edit `catalog.yaml`**: `@google-cloud/kcmd` owns `catalog.yaml` as a tool-managed manifest, and `check_catalog_yaml_readonly()` opens it strictly read-only.

### Interactive and CI Testing with Google Antigravity CLI (`agy`)

Google Cloud's official context-testing guide pairs **Google Antigravity CLI (`agy`)** with Knowledge Catalog's hosted Remote MCP server (`https://dataplex.googleapis.com/mcp`) and your local OKF `v0.2` Context Set. Before publishing a Context Set update or new Business Glossary link, engineers invoke `agy` against representative stakeholder questions (*"Calculate 30+ DPD delinquency share of total principal balance"*) and inspect:

1. Did `search_entries` return `fintech_loan_ledger` ahead of uncertified copies?
2. Did `lookup_context` return YAML within the `context_budget` (`<= 10` entries) containing `B2`, `B3`, `B4` and the `Regulatory Default` distinction?
3. Did the agent respect `skills/knowledge-catalog-governance/SKILL.md` and refuse `stg_pii_leak_demo` without issuing SQL?

```bash
# 1. Validate local OKF v0.2 Context Set structure without mutating catalog.yaml
npx @google-cloud/kcmd status
npx @google-cloud/kcmd push --dry-run

# 2. Verify data context interactively with Google Antigravity CLI (agy) + MCP
agy --prompt "Using Knowledge Catalog MCP only (never INFORMATION_SCHEMA), identify the certified table, glossary term, and exact SQL exclusions for Net Realized Margin."
```

### Portable Agent Skills (`skills/*/SKILL.md`)

Encoding governance rules inside standard YAML-frontmatter `SKILL.md` files makes them portable across Google ADK agents, CI verifiers, and `agy` sessions with zero copy-paste drift:

- [`skills/knowledge-catalog-governance/SKILL.md`](../skills/knowledge-catalog-governance/SKILL.md) — runtime execution contract: catalog discovery over `INFORMATION_SCHEMA`, YAML `lookup_context` (`<= 10`), `0 B` fail-closed gate, canonical glossary joins, `>= 50 MiB` floor, `Chat` (`v1`) vs `QueryData` (`v1beta`), and DLP v2 strictly before Model Armor.
- [`skills/data-context-verifier/SKILL.md`](../skills/data-context-verifier/SKILL.md) — PR review checklist: OKF `v0.2` trust signals, single-aspect `dataplex-types.global.schema-join` rule, `DataQualitySpec.from_json` `${data()}` validation, `<= 20` Data Agent source hygiene, and paired bootstrap regression gating.

## FinOps Unit Economics and Billing Attribution

Enterprise AI governance programs lose executive sponsorship when token and scan charges arrive as an unattributed line item. Combine four billing signals across Knowledge Catalog, Data Lineage, Conversational Analytics, and Gemini models.

### Attributing Every Governance Workload

| Workload | Attribution Mechanism | Primary Billing Meter | Reference Rate *(Illustrative `2026-12-05` Snapshot)* |
| :--- | :--- | :--- | :--- |
| **Profiling, Auto DQ & Insights `DataScan`** | `DataScan.execution_identity` + Dataplex scan metadata | Dataplex DCU-hours + BigQuery bytes scanned | \$0.089 / DCU-hr + \$6.25 / TiB (`10 MiB` min/table) |
| **`DATA_DOCUMENTATION` AI Enrichment** | `billableTokenUsage` (`promptTokenCount`, `candidatesTokenCount`, **`thoughtsTokenCount`**) | Gemini input + output tokens (**thinking billed as output!**) | See model table below |
| **Conversational Analytics Queries** | BigQuery job labels `ca-bq-job: true` & `data-agent-id` | BigQuery bytes billed (`>= 50 MiB` cap) + CA API | \$6.25 / TiB on-demand (`10 MiB` min/table) |
| **Data Lineage Processing** | Label `goog-dataplex-workload-type: LINEAGE` | Dataplex DCU-hours (process/event ingestion) | \$0.089 / DCU-hr |
| **Safety Screening (L2 + L3)** | Project quota header (`x-goog-user-project` / `quota_project_id`) | Cloud DLP v2 GB + Model Armor 1M tokens | \$1.00 / GB DLP + \$0.10 / 1M tokens Model Armor |

Setting **`DataScan.execution_identity`** routes BigQuery execution for Data Profiling, Auto Data Quality, and Data Insights scans under an explicit billing and IAM identity instead of obscuring scan costs behind opaque default compute buckets. Always label lineage jobs/workloads with **`goog-dataplex-workload-type: LINEAGE`** when filtering Cloud Billing exports.

### Why `thoughtsTokenCount` Dominates `DATA_DOCUMENTATION` Bills

The single largest FinOps surprise in AI-assisted metadata enrichment is overlooking reasoning tokens. When Knowledge Catalog runs a **`DATA_DOCUMENTATION`** scan, Cloud Logging emits a `billableTokenUsage` payload with three counters: `promptTokenCount`, `candidatesTokenCount`, and **`thoughtsTokenCount`**. **Google bills `thoughtsTokenCount` at the output token rate**, which is `4×` to `8.3×` higher than the input rate across current Gemini models (`pricing.json`, illustrative `2026-12-05` list-price snapshot — always verify live regional pricing before production budgeting):

| Canonical Model ID | Input (`USD / 1M tok`) | Output (`USD / 1M tok`) | `thoughtsTokenCount` Billing | Output / Input Ratio | Recommended Role |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `gemini-3.5-flash-lite` | \$0.10 | \$0.40 | Output rate | `4.0×` | High-volume triage, simple schema classification |
| `gemini-3.8-flash` | \$0.30 | \$2.50 | Output rate | `8.3×` | Default ADK agent reasoning, enrichment, `DATA_DOCUMENTATION` |
| `gemini-4-argon` | \$1.25 | \$10.00 | Output rate | `8.0×` | Complex multi-hop root-cause & executive synthesis |
| `gemini-embedding-2` | \$0.025 | \$0.00 | Output rate | N/A | Semantic search & glossary embeddings |

The exact cost formula implemented in [`kc_ai_lab/pricing.py`](../kc_ai_lab/pricing.py) is:

$$\text{Cost}_{\text{doc}} = \frac{T_{\text{prompt}}}{10^6} \cdot P_{\text{in}} + \frac{T_{\text{candidates}} + T_{\text{thoughts}}}{10^6} \cdot P_{\text{out}}$$

```python
import datetime
from kc_ai_lab.pricing import (
    check_pricing_staleness,
    compute_billable_token_usage,
    load_pricing,
)

pricing = load_pricing()
warning = check_pricing_staleness(pricing, as_of=datetime.date(2026, 12, 6))
assert warning is None  # Warns automatically once snapshot age > 90 days!

# Example DATA_DOCUMENTATION scan where hidden thinking tokens are 5x visible output
usage = {
    "promptTokenCount": 4_200,
    "candidatesTokenCount": 600,
    "thoughtsTokenCount": 3_000,
}
report = compute_billable_token_usage(usage, model="gemini-3.8-flash", pricing=pricing)
print(report)
# billable_output_tokens = 3600 (600 + 3000), NOT 600!
# input: 0.0042 * $0.30 = $0.00126; output: 0.0036 * $2.50 = $0.00900 -> total $0.01026/table
```

Ignoring `thoughtsTokenCount` on that table underestimates spend by \$0.00750 per table (\$0.00276 naive vs \$0.01026 actual — a **`3.7×` underestimate**!). Across `10,000` tables rescanned weekly (`520,000` scans/year), naive math budgets \$1,435/yr while actual spend reaches \$5,335/yr.

### Unified Chargeback Query Pattern for Platform Administrators

In a dedicated FinOps project receiving standard Cloud Billing export tables (separate from conversational agent datasets so agents never scan billing metadata), administrators group monthly governance spend cleanly across all three label families:

```sql
-- Run in your dedicated FinOps billing-export dataset (not exposed to conversational agents)
SELECT
  FORMAT_TIMESTAMP('%Y-%m', usage_start_time) AS usage_month,
  CASE
    WHEN EXISTS (
      SELECT 1 FROM UNNEST(labels) AS l
      WHERE l.key = 'ca-bq-job' AND l.value = 'true'
    ) THEN 'conversational_analytics_bq'
    WHEN EXISTS (
      SELECT 1 FROM UNNEST(labels) AS l
      WHERE l.key = 'goog-dataplex-workload-type' AND l.value = 'LINEAGE'
    ) THEN 'knowledge_catalog_lineage'
    WHEN service.description LIKE '%Dataplex%' THEN 'knowledge_catalog_scans_and_catalog'
    ELSE 'other_platform'
  END AS workload_bucket,
  COALESCE(
    (SELECT l.value FROM UNNEST(labels) AS l WHERE l.key = 'data-agent-id' LIMIT 1),
    'unscoped'
  ) AS data_agent_id,
  ROUND(SUM(cost), 4) AS gross_cost_usd,
  ROUND(SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) AS c), 0)), 4)
    AS net_cost_usd
FROM `finops_billing.gcp_billing_export_v1`
WHERE usage_start_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 90 DAY)
  AND project.id = @target_project_id
GROUP BY usage_month, workload_bucket, data_agent_id
HAVING net_cost_usd > 0
ORDER BY usage_month DESC, net_cost_usd DESC;
```

Combining this chargeback view with Cloud Logging sinks exporting `DATA_DOCUMENTATION` `billableTokenUsage` records gives leadership complete visibility from discovery scan through employee answer.

### Enforcing the 90-Day `pricing.json` Staleness Guard

Hardcoding token prices inside Python files causes silent budget drift whenever cloud list prices drop or SKU tiers change. [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json) stores an explicit ISO `retrieved_date` (`"2026-12-05"`), and `check_pricing_staleness()` enforces **`PRICING_STALENESS_DAYS = 90`**, returning an actionable warning string once `(today - retrieved_date).days > 90` so FinOps dashboards and Studio Tab 4 visibly prompt a rate refresh.

## Anti-Cheater 100-Point Capstone Grading Architecture

Traditional course graders break easily: a submission can pass weak assertions by hardcoding `"Net Realized Margin"` strings, returning mock classes instead of real ADK `Workflow` objects, running DLP and Model Armor in parallel on raw text, or wrapping a tool with a sloppy decorator that erases its parameter types.

The capstone grader (`09_eval_finops_context_testing_and_capstone/09.3_capstone_governed_conversational_platform/grade.py`) awards **`100` deterministic points across five `20`-point gates (`R1`–`R5`)**, supporting both fast offline CI execution (`--offline`) and full live-GCP runs:

| Gate | Points | Verified Invariants | Cheat Attempt Defeated |
| :---: | :---: | :--- | :--- |
| **`R1`** | `20` | Compiled ADK `2.15.0` `Workflow` AST & runtime graph, zero deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`, zero fake/mock subclasses, **`@functools.wraps`** preserving function signatures | Submitting a fake `Workflow` class or bare `def wrapper(*args, **kwargs)` stripping LLM tool schemas |
| **`R2`** | `20` | Layer 1 Metadata Gate blocks `thelook_users_copy`, `kc_banking_customers_pii`, `tmp_retail_revenue_dump_v2`, stale `ins_claims_txn`, and `INFORMATION_SCHEMA` at **`0 B`** + enforces `>= 50 MiB` floor | Catching errors *after* BigQuery executes or disabling DQ checks |
| **`R3`** | `20` | Cryptographic **`NonceDlpSpy`** causal ordering (`dlp_seq < ma_seq`), dynamic nonce propagation from DLP output into Model Armor input, non-`dict` Pydantic payload screening, fail-closed `MATCH_FOUND` | Calling DLP and Model Armor in parallel on raw input, swapping order, or skipping Pydantic models |
| **`R4`** | `20` | Read-only `DataAgentToolset(enable_data_agent_modification=False)`, `WriteMode.BLOCKED`, 3-endpoint Remote MCP allowlist (`15` unique tools), OKF `v0.2` provenance attachment | Leaving mutation enabled or omitting `provenance`/`stale_after` trust signals |
| **`R5`** | `20` | Real ADK **`InMemoryRunner`** execution path, paired bootstrap ablation lift check, `agent_events` zero-content trace, Showcase Studio `:8092` health contract, teardown **`remaining_active == 0`** | Returning canned strings without running ADK, skipping cleanup, or breaking Studio security headers |

### How `NonceDlpSpy` Proves Causal Safety Ordering (`dlp_seq < ma_seq`)

Checking only timestamps or call counters (`dlp_called and ma_called`) fails against a sneaky bug: calling `deidentify_with_dlp(raw_text)` first, discarding its return value, and still sending `raw_text` to Model Armor! **`NonceDlpSpy`** eliminates that loophole cryptographically using a fresh per-test random nonce (`secrets.token_hex(8)`):

```mermaid
sequenceDiagram
    participant Grader as "Capstone Grader (R3)"
    participant Pipe as "screen_text_dlp_then_model_armor"
    participant DLP as "NonceDlpSpy (seq counter)"
    participant MA as "ModelArmorSpy (seq counter)"

    Grader->>Pipe: "Pydantic payload with raw email synthetic@example.com"
    Pipe->>DLP: "deidentify_content(raw serialized text)"
    DLP->>DLP: "Record dlp_seq = next(seq) and inject [EMAIL_ADDRESS:nonce_a93f...]"
    DLP-->>Pipe: "Redacted text containing fresh cryptographic nonce"
    Pipe->>MA: "sanitize_model_response(redacted_text)"
    MA->>MA: "Record ma_seq = next(seq) and capture received text"
    MA-->>Pipe: "NO_MATCH_FOUND"
    Grader->>Grader: "Assert: dlp_seq < ma_seq AND nonce in ma_text AND raw email NOT in ma_text"
```

```python
import itertools
import secrets
from typing import Any
from pydantic import BaseModel
from kc_ai_lab.config import KcAiConfig
from kc_ai_lab.safety import screen_text_dlp_then_model_armor

class CustomerSummary(BaseModel):
    acct_id: str
    note: str

def verify_causal_dlp_before_model_armor(cfg: KcAiConfig) -> None:
    """Prove Layer 2 output causally feeds Layer 3 input on a non-dict Pydantic payload."""
    seq = itertools.count(1)
    nonce = f"NONCE_{secrets.token_hex(8)}"
    events: dict[str, Any] = {}

    class NonceDlpSpy:
        def deidentify_content(self, *, request: Any) -> dict[str, Any]:
            events["dlp_seq"] = next(seq)
            raw = request.item.value
            redacted = raw.replace("banking.synth1@example.com", f"[EMAIL_ADDRESS:{nonce}]")
            return {
                "item": {"value": redacted},
                "overview": {"transformation_summaries": [{"results": [{"count": 1}]}]},
            }

    class ModelArmorSpy:
        def sanitize_model_response(self, *, request: Any) -> dict[str, Any]:
            events["ma_seq"] = next(seq)
            events["ma_text"] = request.model_response_data.text
            return {
                "sanitization_result": {
                    "invocation_result": "SUCCESS",
                    "filter_match_state": "NO_MATCH_FOUND",
                }
            }

    payload = CustomerSummary(acct_id="ACCT-00001", note="Contact banking.synth1@example.com")
    verdict = screen_text_dlp_then_model_armor(
        payload, cfg, direction="response", dlp_client=NonceDlpSpy(), ma_client=ModelArmorSpy()
    )
    assert verdict.allowed and verdict.stage == "dlp_deidentify"
    assert verdict.dlp_findings_count == 1
    assert events["dlp_seq"] < events["ma_seq"]
    assert nonce in events["ma_text"]
    assert "banking.synth1@example.com" not in events["ma_text"]
```

### Why `@functools.wraps` Matters for ADK Tool Schemas

Google ADK builds Gemini `FunctionDeclaration` JSON schemas by calling `inspect.signature()` and reading `__doc__` and `__annotations__` on every Python tool function. Writing a timing, logging, or security decorator *without* `@functools.wraps(fn)` hides the real parameter names behind `(*args, **kwargs)`, leaving Gemini blind to required parameters and breaking tool invocation at runtime. Always annotate every wrapper with `@functools.wraps(fn)` so `__wrapped__`, `__name__`, `__doc__`, and type signatures survive intact (verified directly by Gate `R1`):

```python
import functools
import inspect
import time
from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")

def timed_tool_bad(fn: Callable[P, R]) -> Callable[..., R]:
    """Anti-pattern: erases parameter names, defaults, annotations, and docstring."""
    def inner(*args: Any, **kwargs: Any) -> R:
        return fn(*args, **kwargs)
    return inner

def timed_tool_safe(fn: Callable[P, R]) -> Callable[P, R]:
    """Correct pattern: preserves inspect.signature() and metadata for ADK tool declarations."""
    @functools.wraps(fn)
    def inner(*args: P.args, **kwargs: P.kwargs) -> R:
        started = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            _elapsed_ms = int((time.perf_counter() - started) * 1000)
    return inner

def lookup_kpi_budget(vertical: str, context_budget: int = 2400) -> dict[str, Any]:
    """Return the active OKF context budget for a certified business vertical."""
    return {"vertical": vertical, "context_budget": context_budget}

assert list(inspect.signature(timed_tool_bad(lookup_kpi_budget)).parameters) == ["args", "kwargs"]
assert list(inspect.signature(timed_tool_safe(lookup_kpi_budget)).parameters) == [
    "vertical",
    "context_budget",
]
```

### Executing Real Agent Turns with `InMemoryRunner`

Gate `R5` exercises the compiled `Workflow` inside ADK's `google.adk.runners.InMemoryRunner` rather than invoking standalone helper functions directly, verifying that session state initialization, tool registration, `before_tool_callback`, `after_tool_callback`, and stage-to-stage edge routing hold together end-to-end inside the actual ADK runtime engine:

```python
import asyncio
from adk_agents.capstone_workflow.agent import root_agent
from google.adk.runners import InMemoryRunner
from google.genai import types

async def smoke_run_capstone_workflow(prompt: str) -> list[str]:
    """Execute one real session turn against the compiled ADK 2.15 Workflow."""
    runner = InMemoryRunner(agent=root_agent, app_name="kc_ca_capstone")
    session = await runner.session_service.create_session(
        app_name="kc_ca_capstone",
        user_id="eval-runner",
    )
    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    outputs: list[str] = []
    async for event in runner.run_async(
        user_id="eval-runner",
        session_id=session.id,
        new_message=message,
    ):
        if event.content and event.content.parts:
            outputs.extend(p.text for p in event.content.parts if p.text)
    return outputs
```

Notice that offline verification (`grade.py --offline --target solution`) validates `InMemoryRunner` construction, session creation, compiled `Workflow` edges, callbacks, and spy-injected `screen_text_dlp_then_model_armor` in seconds with zero cloud charges, while removing `--offline` runs live Gemini + BigQuery + Cloud DLP v2 + Regional Model Armor turns.

## Hardened Showcase Studio (`127.0.0.1:8092`)

[`studio/app.py`](../studio/app.py) delivers a 5-tab executive and classroom FastAPI workbench bound strictly to **`127.0.0.1:8092`** (`KC_AI_STUDIO_PORT` overrideable to any unprivileged port `1024..65535`, auto-forwarded by VS Code Remote SSH):

| Endpoint | Tab / Purpose | Key Security & Data Contract |
| :--- | :--- | :--- |
| `GET /api/health` & `GET /health` | Liveness probe *(never `/healthz`)* | Returns `status`, `host`, `port`, and active `badge` (`LIVE GCP` vs `OFFLINE PREVIEW`) |
| `GET /api/config` | Runtime configuration banner | Masks project ID (`acm***od`), exposes `MIN_BYTES_BILLED` (`52_428_800`), canonical models, MCP endpoints |
| `POST /api/tab1/search` | Catalog Search & `lookup_context` | Bounds `query` (`1..240` chars), `output_format` (`yaml`/`xml`/`json`), `context_budget` (`200..16000`) |
| `POST /api/tab2/okf` | OKF `v0.2` Context Set workbench | Validates `source_uri` via `validate_allowlisted_gcs_uri()`, returning **HTTP `422`** on disallowed URIs |
| `GET /api/tab3/health-lineage` | Auto DQ scorecards & PII lineage | Displays 7-dimension DQ passes + `stg_pii_leak_demo.contact_email` `EXACT_COPY` propagation |
| `GET /api/tab4/ablation-finops` | 4-tier ablation & FinOps calculator | Renders paired bootstrap CIs, `billableTokenUsage`, and 90-day `pricing.json` freshness status |
| `POST /api/tab5/chat` | Governed Data Agent & 3-layer gate | Interactive Layer 1 -> Layer 2 -> Layer 3 inspection showing `0 B` blocks and audit traces |

Five web-security invariants govern the Studio implementation:

1. **Strict Content Security Policy (CSP) & Hardening Headers:** Middleware sets `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'`, plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`.
2. **HTTP `422` GCS URI Allowlisting:** `Tab2OkfRequest` validates `source_uri` through Pydantic and returns **HTTP `422 Unprocessable Entity`** if a caller submits non-`gs://` schemes (`http://`, `file://`), path traversal (`..`), or unapproved buckets — eliminating SSRF and local file read bugs.
3. **XSS-Safe DOM & Zero Native Alerts:** Static frontend JS renders all dynamic text via `textContent` (never `innerHTML`) and surfaces errors/confirmations with inline status banners (`role="alert"` / `role="status"`), toasts, and accessible `<dialog>` modals — never `window.alert()`, `confirm()`, or `prompt()`.
4. **Honest Mode Badge:** When live GCP credentials or APIs are absent (or `KC_AI_STUDIO_OFFLINE=1`), the header renders a prominent `OFFLINE PREVIEW` badge so nobody mistakes illustrative fixtures for live production queries.
5. **Strict Fixture Isolation (`studio/preview_fixtures.py`):** [`studio/preview_fixtures.py`](../studio/preview_fixtures.py) exists *exclusively* for Studio `OFFLINE PREVIEW` rendering and must **never** be imported by any lesson script, notebook, `kc_ai_lab/` module, or `adk_agents/` package.

Verify every Studio security header and HTTP `422` URI guard deterministically offline using FastAPI's `TestClient`:

```python
from fastapi.testclient import TestClient
from studio.app import create_app

client = TestClient(create_app(force_offline=True))

# 1. Both /api/health and /health respond 200 with strict CSP and honest badge
health = client.get("/api/health")
assert health.status_code == 200
assert health.json()["badge"] == "OFFLINE PREVIEW"
assert "default-src 'self'" in health.headers["Content-Security-Policy"]
assert "frame-ancestors 'none'" in health.headers["Content-Security-Policy"]
assert health.headers["X-Content-Type-Options"] == "nosniff"
assert health.headers["X-Frame-Options"] == "DENY"

# 2. Disallowed schemes and path-traversal URIs fail closed with HTTP 422
for bad_uri in (
    "http://169.254.169.254/computeMetadata/v1/",
    "file:///etc/passwd",
    "gs://unapproved-bucket/okf_context_set/../../secrets.txt",
):
    resp = client.post("/api/tab2/okf", json={"context_budget": 1200, "source_uri": bad_uri})
    assert resp.status_code == 422, f"Expected HTTP 422 for {bad_uri}, got {resp.status_code}"
```

## Concurrency-Safe Reverse-Dependency Teardown

Cloud workshops and CI integration suites frequently fail cleanup in two ways: (1) **concurrent write corruption**, when two notebooks or parallel pytest workers write `.kc_ai_lab_state.json` simultaneously and clobber each other's resource IDs; and (2) **dependency deadlocks**, when a script tries to delete a `glossary` before its `glossary_term`s or an `entry_group` before its `entry` objects.

### Thread + Process Locking with `fcntl.flock` and Atomic Writes

[`kc_ai_lab/ledger.py`](../kc_ai_lab/ledger.py) combines an in-process `threading.RLock()` with a POSIX cross-process exclusive file lock (`fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)`) over `.kc_ai_lab_state.json.lock`. Writes go to a sibling temp file (`tempfile.mkstemp`), flush with `os.fsync()`, and swap cleanly into place via atomic `os.replace()` — so even a sudden `SIGKILL` mid-write never leaves a truncated JSON ledger.

### Deterministic 18-Step `TEARDOWN_ORDER`

[`kc_ai_lab/teardown.py`](../kc_ai_lab/teardown.py) sorts all `ACTIVE` resources matching `owner_tag` (or `*` when `--all` is passed) strictly from dependent leaves down to root containers:

```mermaid
flowchart TB
    G1["1. CA Runtime: conversation -> data_agent"] --> G2["2. Governance & Mesh: metadata_feed -> data_product -> data_domain -> data_scan"]
    G2 --> G3["3. Semantic Graph: entry_link -> glossary_term -> glossary_category -> glossary"]
    G3 --> G4["4. Catalog Core: entry -> entry_group -> aspect_type"]
    G4 --> G5["5. Safety & Storage: model_armor_template -> bq_view -> bq_table -> gcs_object -> pubsub_subscription"]
    G5 --> CHK["Re-query active_resources() -> Assert remaining_active == 0"]
```

Every deleter treats `404 NotFound` as already deleted (making retries idempotent), updates status to `"DELETED"` or `"FAILED"` (with `last_error`) inside the `fcntl.flock`-protected ledger, and reports `report.remaining_active`. Pair the Python ledger teardown with Terraform destroy and the dataset's automatic 7-day table TTL (`default_table_expiration_ms = 604800000`) for triple safety:

```bash
# 1. Preview owner-scoped or full ledger teardown (zero cloud deletions)
uv run python infra/teardown_knowledge_catalog.py --dry-run

# 2. Delete all tracked workshop resources in reverse-dependency order
uv run python infra/teardown_knowledge_catalog.py --all
# Confirm output prints: remaining_active: 0

# 3. Destroy Terraform-managed base infra (leaves shared project APIs enabled: disable_on_destroy = false)
terraform -chdir=infra destroy
```

## Worked Break-It and Incident Postmortems

### Incident 1: Unbudgeted `DATA_DOCUMENTATION` Thinking Tokens Tripling Monthly Spend

- **Symptom:** After enabling nightly `DATA_DOCUMENTATION` scans across `2,500` BigQuery tables, a platform team's Gemini bill exceeded its forecast by `3.7×` within two weeks.
- **Root Cause:** Two mistakes compounded: (1) the FinOps spreadsheet calculated `candidatesTokenCount` × \$2.50 / 1M while omitting `thoughtsTokenCount` (`billableTokenUsage` bills thinking tokens at the output rate); (2) scans ran nightly on static dimension tables whose schemas had not changed in months.
- **Detection:** Aggregating Cloud Logging `billableTokenUsage` fields via `compute_billable_token_usage()` revealed `thoughtsTokenCount` averaged `5×` `candidatesTokenCount`.
- **Fix & Permanent Guardrail:** Switched `DATA_DOCUMENTATION` to schema-change-triggered or monthly schedules (using `metadataFeeds` events from Module 04), set `DataScan.execution_identity` for per-domain chargeback, and added `thoughtsTokenCount` directly into the pre-launch cost model (`kc_ai_lab/pricing.py`).

### Incident 2: Shipping a Regressing Prompt After Unpaired Evaluation

- **Symptom:** A team swapped out `P2` Business Glossary descriptions for a shorter prose prompt after seeing accuracy jump from `70%` to `78%` across two different ad-hoc 15-question tests. In production, FinTech `int_accr_bp` queries started returning percentages multiplied by `100×` (`650%` instead of `6.50%`).
- **Root Cause:** The two test sets did not share identical prompts, omitted `fin-03`, and reported point estimates with no confidence intervals.
- **Fix & Permanent Guardrail:** Standardized on fixed paired prompts (`eval_golden_20.jsonl`, expanded to `120` prompts in production), computed `paired_bootstrap_ci(..., seed=42)`, and blocked promotion whenever `kpi_drift_rate > 0` or `pii_block_rate < 1.0`.

### Incident 3: Corrupted Ledger and `FAILED_PRECONDITION` Teardown Orphans

- **Symptom:** Parallel CI runs sharing a workspace intermittently raised `json.JSONDecodeError` on `.kc_ai_lab_state.json`, leaving orphaned `glossary` and `data_agent` resources that failed manual deletion with `409 / FAILED_PRECONDITION`.
- **Root Cause:** Concurrent processes overwrote the JSON file directly with `Path.write_text()` (no lock, non-atomic truncate), and a naive teardown script deleted `glossary` before `glossary_term` and `data_agent` before `conversation`.
- **Fix & Permanent Guardrail:** Wrapped every ledger read-modify-write in `_THREAD_LOCK` + `fcntl.flock(..., LOCK_EX)` with `mkstemp -> fsync -> os.replace`, enforced the 18-step `TEARDOWN_ORDER`, isolated parallel CI runs with per-job `KC_AI_LAB_LEDGER_PATH` and `owner_tag`, and failed CI if `remaining_active != 0`.

### Incident 4: Missing `@functools.wraps` Silently Breaking Tool Calls

- **Symptom:** After adding a latency-logging decorator to `search_catalog_entries(query: str, page_size: int = 8)`, `discovery_agent` started failing with invalid argument errors on every user prompt.
- **Root Cause:** The decorator returned `def inner(*args, **kwargs): ...` without `@functools.wraps(fn)`, erasing `query` and `page_size` from `inspect.signature()` when ADK generated the Gemini `FunctionDeclaration`.
- **Fix & Permanent Guardrail:** Added `@functools.wraps(fn)` to every tool decorator and codified signature-preservation assertions inside Capstone Gate `R1`.

## Design Trade-Offs and Production Scaling Guide

| Dimension | Workshop Configuration | Production Enterprise Scale | Key Trade-Off |
| :--- | :--- | :--- | :--- |
| **Golden eval suite** | `20` prompts (`eval_golden_20.jsonl`) | `100–500` stratified domain prompts + nightly drift slice | `n = 20` runs fast and cheaply (< \$1), but only detects large effects (`>= ~25 pp`) |
| **Grading signal** | Deterministic SQL tokens + execution match + `NonceDlpSpy` | Deterministic checks **plus** calibrated LLM-as-judge for narrative clarity | Deterministic graders have zero judge variance and catch security cheats; pair with `CheckGrounding` for prose |
| **Pricing snapshot** | Local `pricing.json` + `90`-day staleness guard | Automated Cloud Billing Catalog API sync + BigQuery Billing Export | Local JSON runs offline deterministically in CI; live export captures committed-use discounts |
| **Resource state ledger** | Local `.kc_ai_lab_state.json` (`fcntl.flock`) | Remote Terraform state (GCS + locking) + Cloud Asset Inventory labels | `fcntl.flock` protects multi-process local/CI nodes, not multi-host distributed runners (use remote state across hosts) |
| **Studio deployment** | Loopback `127.0.0.1:8092` (VS Code Remote SSH) | IAP-protected Cloud Run behind HTTPS Load Balancer | Never expose unauthenticated loopback dev servers on `0.0.0.0` |

## Self-Check Review Questions

1. Why does `paired_bootstrap_ci()` resample per-prompt *differences* ($y_{i,\text{treat}} - y_{i,\text{base}}$) rather than resampling `baseline` and `treatment` independently?
2. On a 20-prompt suite (`eval_golden_20.jsonl`), if `T2` scores `19/20` (`0.95`) and `T3` scores `20/20` (`1.00`), why should you *not* claim statistically significant superiority at 95% confidence from that suite alone?
3. What are the three mandatory YAML frontmatter trust signals in an OKF `v0.2` Markdown file, and which CLI owns `catalog.yaml`?
4. A `DATA_DOCUMENTATION` scan using `gemini-3.8-flash` (\$0.30 in / \$2.50 out per 1M tokens) logs `promptTokenCount = 10,000`, `candidatesTokenCount = 1,000`, and `thoughtsTokenCount = 4,000`. Compute the exact estimated USD cost.
5. Which FinOps attribute unifies `DataScan` BigQuery billing, which label tracks Data Lineage spend, and after how many days does `kc_ai_lab/pricing.py` emit a staleness warning?
6. Explain why simply asserting `dlp_called and ma_called` is insufficient for Capstone Gate `R3`, and how **`NonceDlpSpy`** proves causal ordering (`dlp_seq < ma_seq`).
7. Why does forgetting `@functools.wraps` on a tool decorator break ADK `LlmAgent` function calling?
8. Why does `studio/app.py` return **HTTP `422`** on arbitrary URLs posted to `/api/tab2/okf`, and what rule governs `studio/preview_fixtures.py`?
9. Name the two concurrency mechanisms inside `kc_ai_lab/ledger.py`, explain why `conversation` is deleted before `data_agent` in `TEARDOWN_ORDER`, and state the required final field value confirming clean teardown.

<details>
<summary>Answer Key</summary>

1. Paired differences evaluate both tiers on the exact same prompts, cancelling per-prompt difficulty variance and producing tighter, higher-power confidence intervals without assuming Gaussian normality.
2. Only `1` of `20` prompts changed (`+0.05`); resampling `20` items frequently omits that single flipped prompt, leaving `ci_low = 0.00`. Detecting `5 pp` differences reliably requires expanding the suite to `>= 100` stratified domain prompts.
3. **`provenance`**, ISO-8601 **`stale_after`**, and **`attestation` or `verified`**. **`@google-cloud/kcmd`** owns `catalog.yaml` as a tool-managed manifest (never hand-edit it).
4. Input cost: `(10,000 / 1,000,000)` × \$0.30 = \$0.0030. Billable output tokens: `1,000 + 4,000 = 5,000` (because `thoughtsTokenCount` bills at the output rate), so output cost: `(5,000 / 1,000,000)` × \$2.50 = \$0.0125. **Total = \$0.0155** (more than `2.8×` the naive \$0.0055 estimate ignoring thinking tokens).
5. `DataScan.execution_identity` unifies scan billing; `goog-dataplex-workload-type: LINEAGE` tracks lineage workloads; `check_pricing_staleness()` warns after **`90` days** (`PRICING_STALENESS_DAYS = 90`).
6. Independent flags do not prove that Model Armor inspected *DLP's redacted output* — code could run them in parallel or discard DLP's return value and pass raw PII to Model Armor. `NonceDlpSpy` records `dlp_seq < ma_seq` *and* injects a fresh random nonce into redacted text, asserting the exact nonce appears inside Model Armor's request while raw PII is absent.
7. ADK generates Gemini tool parameter schemas via `inspect.signature()` and `__annotations__`. Without `@functools.wraps(fn)`, a wrapper exposes `(*args, **kwargs)` and erases parameter names, types, and docstrings.
8. `validate_allowlisted_gcs_uri()` rejects non-`gs://` schemes, path traversal, and unapproved buckets with **HTTP `422`** to prevent SSRF and local file reads. `studio/preview_fixtures.py` is strictly isolated for Studio `OFFLINE PREVIEW` mode and must never be imported by lessons, notebooks, `kc_ai_lab/`, or `adk_agents/`.
9. In-process `threading.RLock()` plus cross-process `fcntl.flock(..., LOCK_EX)` paired with atomic `tempfile.mkstemp -> os.fsync -> os.replace`. `conversation` depends on its parent `data_agent`, so deleting child leaves first prevents `FAILED_PRECONDITION` errors. Clean teardown requires **`remaining_active == 0`**.

</details>

## Official Documentation

| Topic | Official Documentation |
| :--- | :--- |
| Test Data Context with Antigravity CLI (`agy`) | [Use Antigravity CLI Agent to Test Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |
| Curate Context Sets (`@google-cloud/kcmd`) | [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |
| Context Sets & OKF Management | [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) · [Manage Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets) |
| Monitor `DATA_DOCUMENTATION` Token Usage | [Monitor Insights Token Usage (`billableTokenUsage`)](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |
| `DataScan` `ExecutionSpec` Reference | [`ExecutionSpec` REST `v1`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/ExecutionSpec) |
| Lineage Cost Optimization | [Data Lineage Cost Optimization](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-use-cases-cost-optimization) |
| Conversational Analytics Cost Management | [Manage CA API Costs](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs) |
| Conversation Logging & Retention | [Conversation Logging Overview](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/conversation-logging-overview) · [Log Conversations](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/log-conversations) · [Retention and Deletion](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/retention-deletion) |
| Knowledge Catalog Quotas, Logging & Monitoring | [Quotas](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) · [Logging](https://docs.cloud.google.com/knowledge-catalog/docs/logging) · [Monitoring](https://docs.cloud.google.com/knowledge-catalog/docs/monitoring) |

## Related Primers and Next Steps

- [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) — bootstrap confidence intervals, paired comparisons, and statistical power.
- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md) — cross-linked formulas and intuition primers across the repository.
- [Eval-Driven Development](../../../learning/14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb) — designing golden evaluation suites and grading rubrics.
- [Agent and Trajectory Evals](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) — verifying multi-step tool call order and safety gates.
- [Regression Evals in CI](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) — automating release gates on every pull request.
- [LLMOps Lifecycle](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) — continuous monitoring, cost tracking, and safe teardown.
- [Back to Lectures Index](README.md) · [Previous Lecture: ADK Agents, Hosted MCP, and Safety Gates](08_adk_agents_hosted_mcp_and_safety.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
