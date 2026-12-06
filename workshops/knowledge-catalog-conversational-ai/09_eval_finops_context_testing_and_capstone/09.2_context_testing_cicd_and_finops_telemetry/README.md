# 09.2 — Context Testing, CI/CD & FinOps Telemetry

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Caching, Layout & Cost](../../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) · [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)

Curating a great Knowledge Catalog once is easy; keeping it trustworthy and cost-bounded six months later—after schemas evolve, new analysts launch Data Agents, and automated profiling and `DATA_DOCUMENTATION` scans run nightly—is where production programs succeed or fail. Without automated context verification in CI and clean cost attribution across BigQuery, Dataplex, and Gemini reasoning tokens, teams hit two silent failure modes: **stale metadata drift** and **unattributed cloud bills**.

This lesson pairs agentic **context-as-code testing**—using **Google Antigravity CLI (`agy`)**, **Data Agent Kit `curate-context`** (`@google-cloud/kcmd`, OKF `v0.2`, tool-managed `catalog.yaml`), and portable **Agent Skills (`skills/*/SKILL.md`)**—with end-to-end **FinOps telemetry**: **`DataScan.execution_identity`** billing unification, **`DATA_DOCUMENTATION` `billableTokenUsage`** (where `thoughtsTokenCount` is billed at the **output** token rate), **`ca-bq-job`** and **`goog-dataplex-workload-type: LINEAGE`** labels, the **90-day `pricing.json` staleness guard**, [`demo.sql`](./demo.sql) over zero-content `kc_ai_workshop.agent_events`, and **`plot_finops_breakdown`**.

## 🧠 Intuition First

Treat data context with the exact same **shift-left CI/CD + FinOps tagging** discipline you already use for application code and Terraform:

1. **Test context before merging (`agy` + `curate-context` + `skills/`):** When a steward edits an OKF `v0.2` Markdown file, **Data Agent Kit (`@google-cloud/kcmd`)** owns the generated `catalog.yaml` manifest (never hand-edit `catalog.yaml`!), while **Google Antigravity CLI (`agy`)** loads your portable skills (`knowledge-catalog-governance` and `data-context-verifier`) and tests realistic analytical questions against the candidate context *before* publishing to Knowledge Catalog.
2. **Attribute every dollar to its real workload:** Conversational analytics spans three billing surfaces—BigQuery scan bytes, Dataplex DataScans / Lineage, and Gemini tokens. Three specific traps distort naive FinOps dashboards:
   - **Thinking-token surprise (`billableTokenUsage`):** Automated `DATA_DOCUMENTATION` scans emit `promptTokenCount`, `candidatesTokenCount`, and **`thoughtsTokenCount`**. Thinking tokens are billed at the **output** rate (for example \$2.50 / 1M instead of \$0.30 / 1M on `gemini-3.8-flash`—over **8×** more expensive than input tokens!). Dropping `thoughtsTokenCount` drastically underestimates spend.
   - **Fragmented DataScan billing:** Setting **`DataScan.execution_identity`** (`dataplex_v1.DataScan.execution_identity`) unifies scan execution and BigQuery compute attribution under a single explicit service identity instead of scattering costs across ad-hoc user accounts.
   - **Stale list-price tables:** Hardcoded rates quietly drift over quarters. `kc_ai_lab.pricing.check_pricing_staleness` warns automatically once `pricing.json`'s `retrieved_date` exceeds **`90` days**.

## Architecture: Context-as-Code CI/CD & FinOps Telemetry

```mermaid
flowchart LR
    subgraph CI["Context-as-Code Authoring & CI"]
        KCMD["Data Agent Kit: curate-context (@google-cloud/kcmd)"] --> OKF["OKF v0.2 Bundle (tool-managed catalog.yaml)"]
        SK["Portable Agent Skills (skills/*/SKILL.md)"] --> AGY["Google Antigravity CLI (agy) Context Tests"]
        OKF --> AGY
    end
    subgraph FIN["Unified FinOps Telemetry"]
        CA["Conversational Analytics (ca-bq-job=true, data-agent-id)"] --> BQEV["kc_ai_workshop.agent_events (Zero-Content)"]
        LIN["Data Lineage Jobs (goog-dataplex-workload-type: LINEAGE)"] --> BILL["Cloud Billing Export"]
        SCAN["DataScan (execution_identity) + billableTokenUsage"] --> BILL
        BQEV --> SQL["demo.sql (p95 Latency, 0 B Blocks, Est. USD)"]
        BILL --> PR["pricing.json (90-Day Staleness Guard) + plot_finops_breakdown"]
    end
    AGY -->|"Verified PR Merge"| CA
```

## Context Testing & Portable Skills Toolchain

| Tool / Artifact | Purpose | Hard Contract / Guardrail |
| :--- | :--- | :--- |
| **Google Antigravity CLI (`agy`)** | Interactive & headless agentic testing of catalog context against realistic prompts | Run read-only queries (`WriteMode.BLOCKED`, `>= 50 MiB` cap) before approving metadata PRs |
| **Data Agent Kit `curate-context`** (`@google-cloud/kcmd`) | Scaffolds, validates, and syncs OKF `v0.2` Context Sets | `catalog.yaml` is **tool-managed**; never hand-edit it (`check_catalog_yaml_readonly`) |
| **OKF `v0.2` Frontmatter** | Carries structured trust signals on every `.md` file | Requires `provenance`, ISO-8601 `stale_after`, and `attestation` or `verified` |
| [`skills/knowledge-catalog-governance/SKILL.md`](../../skills/knowledge-catalog-governance/SKILL.md) | Portable agent instructions enforcing `search_entries → lookup_context → 0 B gate → DLP → Model Armor` | YAML frontmatter (`name`, `description`), tool-agnostic Markdown |
| [`skills/data-context-verifier/SKILL.md`](../../skills/data-context-verifier/SKILL.md) | Portable CI verification checklist for OKF `v0.2`, `schema-join`, DQ YAML, and bootstrap evals | Same skill runs in ADK, Antigravity CLI (`agy`), and CI agents |

```bash
# 1. Inspect / validate OKF v0.2 Context Set via Data Agent Kit (read-only check)
npx @google-cloud/kcmd --help

# 2. Test candidate data context interactively with Google Antigravity CLI
agy --prompt "Using skills/data-context-verifier/SKILL.md, audit data/okf_context_set for missing provenance or stale_after dates."
```

## FinOps Billing Attribution & Token Math

### 1. `DATA_DOCUMENTATION` `billableTokenUsage` Formula

Every `DATA_DOCUMENTATION` run reports three token counters. Because reasoning tokens share the output SKU:

$$
\text{Cost}_{\text{USD}} = \frac{T_{\text{prompt}}}{10^6} \cdot r_{\text{in}} + \frac{T_{\text{candidates}} + T_{\text{thoughts}}}{10^6} \cdot r_{\text{out}}
$$

```python
from kc_ai_lab.pricing import compute_billable_token_usage

usage = {"promptTokenCount": 42_000, "candidatesTokenCount": 3_500, "thoughtsTokenCount": 14_500}
result = compute_billable_token_usage(usage, model="gemini-3.8-flash")
# billable_output_tokens = 18_000 (not 3_500!)
```

Notice that in the example above, ignoring `thoughtsTokenCount` (`14,500` tokens) would underreport output cost by **more than 5×** (`3,500` vs. `18,000` billable output tokens).

### 2. Required FinOps Labels & Scan Identity

| Surface | Field / Label | Required Value | What It Isolates in Billing |
| :--- | :--- | :--- | :--- |
| **Conversational Analytics** | `ca-bq-job` | `"true"` | Separates CA-generated BigQuery jobs from BI dashboards |
| **Conversational Analytics** | `data-agent-id` | `"<agent-slug>"` | Attributes scan cost to each domain Data Agent |
| **Data Lineage** | `goog-dataplex-workload-type` | `"LINEAGE"` | Isolates lineage ingestion/processing from catalog storage |
| **Dataplex DataScans** | `DataScan.execution_identity` | Dedicated SA / unified identity | Unifies DQ, Profile, and `DATA_DOCUMENTATION` execution billing |
| **Zero-Content Telemetry** | `kc_ai_workshop.agent_events` | [`demo.sql`](./demo.sql) | Tracks latency, `0 B` blocks, grounding score, and scan USD per agent |

> [!TIP]
> **Pricing Snapshot Freshness:** Always check `check_pricing_staleness(load_pricing())` in FinOps jobs. Our illustrative snapshot [`kc_ai_lab/pricing.json`](../../kc_ai_lab/pricing.json) is dated `2026-12-05` (\$6.25 / TiB BigQuery on-demand, \$0.30 in / \$2.50 out per `1M` tokens for `gemini-3.8-flash`) and triggers a warning past `90` days; verify live regional prices before production budgeting.

### 3. Zero-Content Telemetry Aggregation (`demo.sql`)

[`demo.sql`](./demo.sql) runs offline dry-run validation via `tools/bq_dry_run.py` and aggregates `kc_ai_workshop.agent_events` by `agent_name`, `data_agent_id`, `tool_name`, and UTC day—computing total calls, `0 B` metadata-gate blocks, p50/p95 latency, mean `grounding_score`, total `bytes_billed`, billable output tokens (`candidates_tokens + thoughts_tokens`), and estimated on-demand scan cost (`bytes_billed / 1099511627776.0 * 6.25`) without ever touching raw prompt text.

### 4. End-to-End CI Workflow Pattern for Context Pull Requests

A lightweight GitHub Actions or Cloud Build pipeline validates every metadata pull request in under 30 seconds before touching production Knowledge Catalog entries:

```yaml
# Illustrative CI step sequence for context-as-code repositories
steps:
  - name: Validate OKF v0.2 & portable skills (offline, $0)
    run: uv run python 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/demo.py --dry-run
  - name: Dry-run FinOps telemetry SQL (offline syntax check)
    run: python tools/bq_dry_run.py 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/demo.sql
  - name: Check pricing snapshot freshness (<= 90 days)
    run: uv run python 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/solution.py --dry-run
  - name: Run 4-tier regression ablation gate
    run: uv run python 09_eval_finops_context_testing_and_capstone/09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/demo.py --dry-run
```

### 5. Four High-Leverage FinOps Optimizations

1. **Right-size Gemini model tiers:** Route simple glossary extraction or routing checks to `gemini-3.5-flash-lite` (\$0.10 in / \$0.40 out per `1M`), core interactive agents to `gemini-3.8-flash` (\$0.30 in / \$2.50 out), and reserve `gemini-4-argon` (\$1.25 in / \$10.00 out) for complex multi-hop synthesis.
2. **Use `LIGHTWEIGHT` profiling first:** Run `DataProfileSpec.Mode.LIGHTWEIGHT` on large candidate tables before scheduling full `STANDARD` profiles or `DATA_DOCUMENTATION` LLM scans.
3. **Eliminate unused downstream tables via Lineage:** Filter Cloud Billing by `goog-dataplex-workload-type: LINEAGE` and trace zero-consumer tables so you stop paying to scan, profile, and document dead staging copies.
4. **Keep `maximum_bytes_billed >= 50 MiB` on every agent tool:** BigQuery bills a `10 MiB` minimum per referenced table on-demand; setting a `50 MiB` floor prevents accidental false failures on small tables while capping runaway scans at `100 MiB` by default (`DEFAULT_MAX_BYTES_BILLED`).

## Hands-On Walkthrough

```bash
# 1. Print context-testing pipeline, labels, DataScan.execution_identity & pricing status (offline)
uv run python 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/demo.py --print-plan

# 2. Validate OKF v0.2 bundle, both Agent Skills, billableTokenUsage & 90-day staleness guard (offline)
uv run python 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/demo.py --dry-run

# 3. Validate demo.sql syntax offline with the repository dry-run checker
../../tools/.venv/bin/python ../../tools/bq_dry_run.py 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/demo.sql

# 4. Run live BigQuery dry-run / query over kc_ai_workshop.agent_events (read-only, >= 50 MiB cap)
uv run python 09_eval_finops_context_testing_and_capstone/09.2_context_testing_cicd_and_finops_telemetry/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive notebook inspecting OKF `v0.2` frontmatter, `thoughtsTokenCount` sensitivity, `pricing.json` staleness detection, and `plot_finops_breakdown`.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `audit_skills_and_okf(workshop_root)` — load `data/okf_context_set` via `load_okf_bundle`, verify `catalog.yaml` is read-only (`tool_managed=True`), and confirm both `skills/*/SKILL.md` files have YAML frontmatter with `name` and `description`.
2. `build_finops_label_bundle(data_agent_id)` — return `{"ca_job_labels": ..., "lineage_labels": {"goog-dataplex-workload-type": "LINEAGE"}}` using `kc_ai_lab.ca_client.build_ca_job_labels`.
3. `estimate_monthly_finops(doc_usage_records, total_bq_bytes, *, model="gemini-3.8-flash", as_of=None)` — sum `compute_billable_token_usage` (including `thoughtsTokenCount` as output!), add `estimate_bq_scan_cost_usd(total_bq_bytes)`, and attach `staleness_warning` from `check_pricing_staleness`.

Compare against [`solution.py`](./solution.py) and run `solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Hand-editing `catalog.yaml`** | Manually alter entries inside `data/okf_context_set/catalog.yaml` | Next `@google-cloud/kcmd` run overwrites manual edits | Treat `catalog.yaml` as read-only (`check_catalog_yaml_readonly`) and edit only source `.md` files |
| **Missing `thoughtsTokenCount`** | Sum only `promptTokenCount + candidatesTokenCount` | Underreports `DATA_DOCUMENTATION` cost by 3×–5× | Always route usage records through `compute_billable_token_usage` |
| **Expired `pricing.json`** | Pass `as_of = retrieved_date + 91 days` | `check_pricing_staleness` returns non-`None` warning string | Run a quarterly FinOps refresh job triggered by the 90-day guard |
| **Unlabeled CA BigQuery jobs** | Pass empty `data_agent_id=""` to `build_ca_job_labels` | Raises `ValueError` | Require both `ca-bq-job=true` and non-empty `data-agent-id` on every CA query |
| **Missing `stale_after` in OKF** | Add Markdown doc without ISO `stale_after` date | `validate_okf_frontmatter` raises `ValueError` in CI | Run `data-context-verifier` + `load_okf_bundle` on every pull request |
| **Ad-hoc DataScan identity** | Create scheduled scan under a developer's user account | Scan breaks when developer leaves; billing fragments | Set `DataScan.execution_identity` explicitly to a dedicated service identity |

## Key Takeaways

- **Automate context QA like code:** Pair Data Agent Kit `curate-context` (`@google-cloud/kcmd`, tool-managed `catalog.yaml`), portable `skills/*/SKILL.md`, and Google Antigravity CLI (`agy`) tests before every metadata release.
- **Count every thinking token:** `DATA_DOCUMENTATION` `billableTokenUsage` bills `thoughtsTokenCount` at the output token rate; protect cost models with the 90-day `pricing.json` staleness guard.
- **Unify billing attribution:** Combine `DataScan.execution_identity`, `ca-bq-job` + `data-agent-id`, `goog-dataplex-workload-type: LINEAGE`, and zero-content `demo.sql` aggregations over `kc_ai_workshop.agent_events`.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Test Context with Antigravity CLI | [Use Antigravity CLI Agent to Test Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |
| Knowledge Catalog — Curate Context Sets | [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |
| Knowledge Catalog — Manage Context Sets | [Manage Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets) |
| Knowledge Catalog — Monitor Insights Token Usage | [Monitor Insights Token Usage](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |
| Knowledge Catalog — Lineage Cost Optimization | [Data Lineage for Cost Optimization](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-use-cases-cost-optimization) |
| Knowledge Catalog — Monitoring | [Monitoring Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/monitoring) |
| Knowledge Catalog — Quotas & Limits | [Quotas and Limits](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
