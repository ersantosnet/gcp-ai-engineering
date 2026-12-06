# Lesson 02.4 — Context Sets, OKF v0.2 & Knowledge Studio

Aspects govern individual tables, Business Glossaries govern KPI terminology, and `schema-join` links govern table joins. Yet an analytics agent still needs **curated operational packaging**: *Which table and concept should I read first? Which parameterized SQL query template is already vetted by Risk? What mistake did users correct in Conversational Analytics last week?* Knowledge Catalog **Context Sets** (`type="context-set"`), authored in the **Open Knowledge Format (`OKF v0.2`)** via `@google-cloud/kcmd` and enriched visually in **Knowledge Studio**, unify those artifacts into versioned, progressive-disclosure agent bundles.

**Foundations Bridge:** [04 · Context Engineering: Token Budgets, Pruning and Sub-Agent Isolation](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) explains progressive disclosure—loading a thin routing index first and pulling deeper documents only when the user's question requires them.

## 🧠 Intuition First

Dumping every SQL snippet, runbook, glossary term, and post-mortem into one giant system prompt creates an unmaintainable wall of text that blows through token budgets and grows stale silently. On the other hand, scattering those same notes across private Confluence pages, Slack threads, and personal notebooks hides them from every AI agent.

An **OKF v0.2 Context Set** treats enterprise data context the same way software engineers treat a well-structured documentation repository:

1. **Progressive Disclosure by Priority Hop:** An agent always reads `agents.md` first (Hop 0—tiny routing rules), then loads only the matching `assets/*` (Hop 1), `documents/concepts/*` (Hop 2), `query-templates/*` (Hop 3), and `learnings/*` (Hop 4) that fit inside its soft `context_budget`.
2. **Explicit Trust Signals in YAML Frontmatter:** Every Markdown document declares *who authored it* (`provenance`), *when it expires* (`stale_after`), and *whether a steward signed off* (`attestation` or `verified`). Stale or unverified notes are caught automatically by CI before reaching production agents.
3. **Two-Way Sync Between Git and Knowledge Catalog:** `@google-cloud/kcmd` synchronizes local OKF bundles cleanly with live `type="context-set"` catalog entries while maintaining a tool-managed `catalog.yaml` manifest.

```mermaid
flowchart LR
    subgraph OKF["OKF v0.2 Bundle (data/okf_context_set/)"]
        CAT["catalog.yaml (Tool-Managed: Do NOT Hand-Edit)"]
        H0["Hop 0: agents.md"] --> H1["Hop 1: assets/*"]
        H1 --> H2["Hop 2: documents/concepts/*"]
        H2 --> H3["Hop 3: query-templates/*"]
        H3 --> H4["Hop 4: learnings/*"]
    end
    OKF <-->|"kcmd init / pull / status / push --dry-run"| KC["Knowledge Catalog Context Set (type=context-set)"]
    KS["Knowledge Studio (Preview: @BqJobs & @BqCA)"] -.Interactive Context Graph.-> KC
    DAK["Data Agent Kit (curate-context)"] -.Iterative Curation.-> OKF
    KC --> A["Conversational Analytics & ADK Agents"]
```

## Anatomy of an OKF v0.2 Bundle (`data/okf_context_set/`)

Inspect the live workshop bundle in [`data/okf_context_set/`](../../data/okf_context_set/) to see every canonical layer working together:

| Path | Hop Rank | Role in Progressive Disclosure | Example in `data/okf_context_set/` |
| :--- | :---: | :--- | :--- |
| `catalog.yaml` | Manifest | **Tool-managed** index declaring `okf_version: "0.2"`, `type: context-set`, `id`, and tracked entries. **Never hand-edit.** | [`catalog.yaml`](../../data/okf_context_set/catalog.yaml) |
| `agents.md` | `0` | Always-loaded routing entrypoint mapping domain questions to assets and naming blocked PII tables (`0 B`). | [`agents.md`](../../data/okf_context_set/agents.md) |
| `assets/*.md` | `1` | Authoritative table grain, primary keys, required filters, and forbidden lookalike traps. | `retail_fct_orders_certified.md`, `fintech_loan_ledger.md` |
| `documents/concepts/*.md` | `2` | Canonical KPI formulas cross-referenced to Business Glossary term IDs. | `net_realized_margin.md`, `incurred_loss_ratio.md` |
| `query-templates/*.md` | `3` | Parameterized, steward-verified GoogleSQL templates (e.g., `@product_segment`). | `fintech_delinquency_rate.md` |
| `learnings/*.md` | `4` | Operational lessons captured from user feedback (`@BqCA-feedback`) and past NL2SQL failures. | `cancelled_orders_trap.md` |

### Mandatory OKF v0.2 Trust Frontmatter

Every `.md` document inside an OKF v0.2 bundle starts with YAML frontmatter enforcing three trust fields validated by `kc_ai_lab.okf.validate_okf_frontmatter()`:

```yaml
---
title: Net Realized Margin
okf_version: "0.2"
kind: concept
glossary_term: net-realized-margin
provenance: finance-controlling
stale_after: "2027-06-30"
verified: true
attestation: "cfo-metrics-council"
---
```

- **`provenance`** (required, non-empty): Identifies the originating team, system, or enrichment pipeline (e.g., `finance-controlling`, `knowledge-studio-enrichment`).
- **`stale_after`** (required, ISO-8601 `YYYY-MM-DD`): Review expiration date enabling automated staleness gates in CI and runtime warnings when a metric policy goes overdue.
- **`attestation` or `verified`** (at least one required): Distinguishes steward-attested production context (`verified: true`, `attestation: "cfo-metrics-council"`) from unreviewed drafts.

### Loading Within a Soft `context_budget`

`kc_ai_lab.okf.load_okf_bundle` reads `catalog.yaml` strictly read-only, parses and validates every Markdown file's frontmatter, orders documents across Hops `0 -> 4`, and honors an optional positive character `context_budget` (always retaining the highest-priority `agents.md` file, truncating only if `agents.md` itself exceeds the budget):

```python
from pathlib import Path
from kc_ai_lab.okf import check_catalog_yaml_readonly, load_okf_bundle

bundle_dir = Path("data/okf_context_set")
manifest = check_catalog_yaml_readonly(bundle_dir)
assert manifest["tool_managed"] is True

full = load_okf_bundle(bundle_dir)
budgeted = load_okf_bundle(bundle_dir, context_budget=1200)
print("Full docs:", len(full["documents"]), "| Budgeted docs:", len(budgeted["documents"]))
print("Skipped under budget:", budgeted["skipped_by_budget"])
```

## Managing Context Sets with `@google-cloud/kcmd` & `curate-context`

Google Cloud ships the `@google-cloud/kcmd` CLI to bridge local Git repositories and hosted Knowledge Catalog Context Sets (`type="context-set"`):

| Command | Purpose | Safety Practice |
| :--- | :--- | :--- |
| `npx @google-cloud/kcmd init` | Initialize a new local OKF v0.2 workspace and generate `catalog.yaml`. | Commit the generated `catalog.yaml` as-is; never edit it manually. |
| `npx @google-cloud/kcmd pull` | Download remote Context Set changes (including Knowledge Studio edits) into your local Git branch. | Pull before starting new edits to avoid overwriting steward changes. |
| `npx @google-cloud/kcmd status` | Inspect local vs remote added, modified, or drifted OKF documents. | Run in pre-commit or PR checks to spot unexpected file drift. |
| `npx @google-cloud/kcmd push --dry-run` | Validate frontmatter, manifest references, and remote diff **without mutating** the catalog. | Mandatory CI gate on every pull request touching `okf_context_set/`. |
| `npx @google-cloud/kcmd push` | Publish approved OKF v0.2 documents to the remote Knowledge Catalog Context Set. | Run only from protected main-branch releases after dry-run passes. |

For iterative authoring, Google Cloud's **Data Agent Kit** provides the **`curate-context`** workflow: an agentic curation loop that inspects your BigQuery schemas, existing glossary terms, and sample user questions, drafts OKF concept and query-template files, and verifies generated SQL accuracy against live answers before you commit and run `kcmd push --dry-run`.

## Knowledge Studio (`@BqJobs`, `@BqCA` & Preview Compliance)

**Knowledge Studio** provides an interactive visual workspace inside Google Cloud Console for exploring and curating the **context graph** connecting tables, glossary terms, `schema-join` relationships, and Context Sets. Rather than authoring every learning from scratch, stewards can ground enrichment tasks in two native Google Cloud telemetry signals:

1. **`@BqJobs`:** Mines historical BigQuery execution logs to uncover recurring joins, filter clauses (such as `status NOT IN ('Cancelled', 'Returned')`), and popular analytical projections.
2. **`@BqCA`:** Captures real user questions, corrections, and thumbs-up/down feedback from **BigQuery Conversational Analytics** sessions, turning repeated agent mistakes directly into reviewed `learnings/*.md` documents (like [`cancelled_orders_trap.md`](../../data/okf_context_set/learnings/cancelled_orders_trap.md)).

> [!WARNING]
> **Knowledge Studio Preview Compliance Caveat:** Knowledge Studio is currently in **Preview** and does **not** yet support **CMEK** (Customer-Managed Encryption Keys), **VPC Service Controls (VPC-SC)**, or **Data Residency (DRZ)**. For strictly regulated workloads requiring CMEK, VPC-SC perimeters, or regional residency guarantees today, author and review your `OKF v0.2` Context Sets through standard GitOps pull requests (`@google-cloud/kcmd`) and GA Knowledge Catalog APIs (`search_entries`, `lookup_context`, glossaries, and custom aspects) instead of enabling Preview Knowledge Studio enrichment.

### Choosing Your Context Authoring Workflow

Match the authoring mode to your team's compliance posture and review workflow:

| Criterion | GitOps OKF v0.2 (`@google-cloud/kcmd`) | Data Agent Kit (`curate-context`) | Knowledge Studio (Preview) |
| :--- | :--- | :--- | :--- |
| **Primary Persona** | Analytics engineers & platform teams | AI engineers building new data agents | Business stewards & governance leads |
| **Source of Truth** | Git repository + pull-request history | Local OKF draft verified against live SQL | Interactive console context graph |
| **Telemetry Signals** | Manual PRs & CI eval failures | Sample question suites & query diffs | Native `@BqJobs` & `@BqCA` feedback |
| **CMEK / VPC-SC / DRZ** | Uses GA catalog & Git controls | Runs inside your authorized workstation/CI | **Not yet supported in Preview** |
| **Recommended Pattern** | Always enabled for production releases | Bootstrap & iterate before PR merge | Enable in non-restricted projects; sync back with `kcmd pull` |

### Verifying Context Quality Before Merging

Run a three-step pre-merge gate on every pull request modifying `data/okf_context_set/`:

1. **Manifest & Trust Parity:** Confirm `catalog.yaml` matches `.md` files on disk (`check_manifest_parity_readonly()`) and every file declares `provenance`, valid ISO-8601 `stale_after`, and `attestation` or `verified`.
2. **Embedded SQL Validation:** Pass every SQL block inside `query-templates/*.md` through `validate_sql_guardrails(readonly_only=True)` so templates never reference `RESTRICTED_TABLES` or `INFORMATION_SCHEMA`.
3. **Dry-Run Push:** Execute `npx @google-cloud/kcmd push --dry-run` to preview remote additions and updates before protected-branch deployment.

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Inspects `data/okf_context_set/catalog.yaml` read-only, validates all OKF v0.2 documents, tests progressive-disclosure budget sweeps (`600`, `1500`, `5000` chars), audits `stale_after` dates, tests invalid frontmatter rejection, prints the `@google-cloud/kcmd` workflow, and runs a read-only Preview-guarded `type=context-set` search when live. |
| [`demo.ipynb`](./demo.ipynb) | Five-runtime interactive notebook loading `data/okf_context_set/`, comparing hop inclusion across character budgets, verifying compliance decision logic, and querying live Context Sets read-only. |
| [`exercise.py`](./exercise.py) | Learner stubs for auditing OKF `stale_after` expirations, gating Knowledge Studio adoption on CMEK/VPC-SC/DRZ requirements, and validating manifest-to-disk parity without modifying `catalog.yaml`. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live read-only Context Set search. |

```bash
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/demo.py --print-plan
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/demo.py
```

## 💥 Break-It & Production Guardrails

- **Hand-Editing `catalog.yaml`:** Manually modifying IDs, entry lists, or metadata inside `catalog.yaml` desynchronizes `@google-cloud/kcmd`'s state tracking and causes `kcmd push` conflicts. Treat `catalog.yaml` strictly as read-only in custom scripts (as enforced by `check_catalog_yaml_readonly()`) and let `@google-cloud/kcmd` manage updates.
- **Promoting Unverified `@BqCA` Feedback Straight to Production:** A single user typing an incorrect correction into a chat session must never auto-publish into `learnings/*.md` with `verified: true`. Require human steward sign-off (`attestation`) in a pull request or Knowledge Studio review queue before merging.
- **Expired `stale_after` Dates Silently Staying Live:** `validate_okf_frontmatter` verifies ISO-8601 syntax, not whether the date has passed today. Schedule a CI or weekly audit comparing `stale_after < today` so outdated fiscal-year KPI rules trigger steward renewal alerts.
- **Skipping `kcmd push --dry-run` in CI:** Pushing straight from a developer machine bypasses frontmatter validation, exposes broken `query-templates/*.md` SQL, and risks clobbering concurrent Knowledge Studio edits. Always gate merges on `load_okf_bundle()`, SQL guardrail checks on embedded templates, and `kcmd push --dry-run`.
- **Enabling Preview Knowledge Studio in a VPC-SC / CMEK Project:** Check regulatory requirements first (see `can_enable_knowledge_studio()` in `solution.py`) so regulated teams stay cleanly inside supported compliance boundaries.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Context Sets Overview | [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) |
| Managing Context Sets (`kcmd`) | [Manage Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets) |
| `curate-context` Workflow | [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |
| Knowledge Studio Guide | [Knowledge Studio](https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio) |
| Compliance (CMEK / VPC-SC / DRZ) | [Security, Privacy, and Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |
| Testing Context with CLI Agents | [Test Data Context with Antigravity CLI](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |

## End of Module 02

You now have the complete semantic layer—typed aspects, hybrid IAM-trimmed search, YAML-compressed `lookup_context`, hierarchical Business Glossaries with GitOps/Sheets stewardship, verified `schema-join` edges, and progressive-disclosure `OKF v0.2` Context Sets. Return to the [Module 02 Overview](../README.md) or proceed to Module 03 (Data Profiling, Auto Data Quality, Data Insights, and Column-Level Lineage).

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
