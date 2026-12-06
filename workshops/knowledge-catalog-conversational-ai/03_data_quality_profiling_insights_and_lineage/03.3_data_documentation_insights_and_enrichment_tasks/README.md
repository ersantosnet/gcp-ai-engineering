# Lesson 03.3 — Data Documentation, Insights & Enrichment Tasks

**Foundations & Go Deeper:** Connect metadata enrichment over structured tables and unstructured SOP documents to graph-grounded retrieval in [GraphRAG & Structured Retrieval](../../../../learning/13-retrieval-augmented-generation/05_graphrag_and_structured_retrieval.ipynb).

## 🧠 Intuition First

Look at `kc_ai_workshop.fintech_loan_ledger` in `data/seed_kc_mesh.sql`. Its columns are named `dpd_bkt_cd`, `int_accr_bp`, `woff_flg`, and `prin_bal_usd`. Even a strong LLM looking only at the schema has to guess whether `int_accr_bp = 650` means `6.50%` (basis points divided by `10000.0`) or `\$650`, and whether regulatory default starts at `B2` (30+ DPD) or `B4` (90+ DPD) plus `woff_flg = 1`.

Writing descriptions by hand for 10,000 tables fails because stewards run out of time before schemas stop changing. Blindly auto-publishing ungrounded LLM guesses fails even harder because hallucinated definitions turn into authoritative catalog lies. Knowledge Catalog solves that tension with two complementary engines:

1. **`DATA_DOCUMENTATION` Scans (`dataplex_v1.DataDocumentationSpec`):** Single-table insight generation that pairs schema structure and `data-profile` statistics to draft table overviews, column descriptions, and starter SQL queries (`TABLE_AND_COLUMN_DESCRIPTIONS`, `SQL_QUERIES`, or `ALL`), alongside unstructured insights over BigLake Object Tables.
2. **Enrichment Tasks (Preview):** Batch catalog-wide workflows that ingest external **knowledge signals** (such as the Markdown and PDF SOPs in `data/knowledge_signals/`), generate up to **`250` proposals per batch** across up to **`500` target resources** (typically finishing in **`20–60 min`**), and gate auto-publication behind calibrated confidence and steward-accuracy thresholds.

```mermaid
flowchart LR
  TBL["Structured Tables (fintech_loan_ledger)"] --> DOC["DATA_DOCUMENTATION Scan (DataDocumentationSpec)"]
  PROF["Data Profile Aspect (03.1)"] --> DOC
  SOP["GCS Knowledge Signals (data/knowledge_signals/*.md, *.pdf)"] --> ENR["Enrichment Task (<= 500 Resources, 20-60 min)"]
  TBL --> ENR
  DOC --> PROP["Draft Descriptions & Starter SQL"]
  ENR --> BATCH["Review Batch (<= 250 Proposals)"]
  BATCH --> GUARD{"Confidence >= 85% AND |Delta Accuracy| <= 5pp?"}
  GUARD -->|"Yes (Tier 3/4)"| PUB["Auto-Publish to Catalog Overview & Schema"]
  GUARD -->|"No"| REV["Human Steward Review Queue"]
  PUB --> CTX["Grounded lookup_context() for Agents"]
```

## Comparing `DATA_DOCUMENTATION` Scans vs. Enrichment Tasks

Use `DATA_DOCUMENTATION` scans for fast, single-table statistical documentation and starter SQL; use **Enrichment Tasks** when business meaning lives outside the table in SOPs, data dictionaries, or code repositories.

| Capability | `DATA_DOCUMENTATION` Scan | Enrichment Task (Preview) |
| :--- | :--- | :--- |
| **SDK / API Surface** | `dataplex_v1.DataDocumentationSpec` (`DataScanServiceClient`) | Preview batch orchestration (Console / REST / connectors) |
| **Input Signals** | Table schema, existing descriptions, `data-profile` aspect, query patterns | Schema + external connectors & GCS SOP signals (`data/knowledge_signals/`) |
| **Generation Scope** | `TABLE_AND_COLUMN_DESCRIPTIONS`, `SQL_QUERIES`, or `ALL` | Table/column business descriptions, glossary mappings, structured aspects |
| **Scale & Cadence** | Per-table scan (on-demand or scheduled) | Up to **`500` target resources**, **`20–60 min`** runtime, **`250` proposals/batch** |
| **Structured vs. Unstructured** | Structured BQ tables + unstructured ObjectTable insights | Joins unstructured SOP prose directly onto structured column metadata |
| **Publication Control** | Draft insights or `catalog_publishing_enabled=True` | Human steward review queue or gated auto-publish (`>= 85%` / `<= 5pp`) |

## The 4 Enrichment Maturity Tiers

Move through the four maturity tiers sequentially instead of jumping straight to autonomous publishing. Each tier adds evidence or measurement before reducing human friction.

| Tier | Name | Grounding Inputs | Approval Mode | When to Graduate |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Basic** | Table schemas and `data-profile` stats only | 100% manual steward approval | Baseline schema coverage established; cryptic codes identified |
| **2** | **Grounded** | Schemas + GCS SOPs (`data/knowledge_signals/`), dbt/LookML docs, glossary | Manual review in batches (`<= 250` proposals) | Steward edit rate drops as external SOPs resolve code columns (`dpd_bkt_cd`) |
| **3** | **Automated** | Grounded signals + scheduled enrichment runs | Auto-publish when confidence `>= 85%` **and** sampled accuracy delta `<= 5pp` | Two consecutive audit batches pass both thresholds with zero KPI regressions |
| **4** | **Self-learning** | Automated + steward accept/reject feedback loops & eval telemetry | Continuous guarded auto-publish with automatic rollback to Tier 2 on drift | Ongoing quarterly steward spot-checks and drift alerting via `metadataFeeds` |

### The `85%` Confidence / `<= 5pp` Accuracy Auto-Publish Guard

Why pair confidence with a steward-verified accuracy delta? An LLM can be `94%` confident about a wrong internal acronym (`dpd_bkt_cd`). Let $c_i \in [0, 1]$ be proposal confidence, $A_{\text{auto}}$ be human-audited accuracy on a stratified sample of auto-publish candidates, and $A_{\text{human}}$ be baseline steward accuracy. Auto-publish is permitted only when both conditions hold:

$$c_i \ge 0.85 \quad \text{and} \quad (A_{\text{human}} - A_{\text{auto}}) \le 0.05$$

In Python, evaluate every proposal strictly fail-closed:

```python
def can_auto_publish(confidence: float, human_acc: float, auto_acc: float) -> bool:
    return confidence >= 0.85 and (human_acc - auto_acc) <= 0.05
```

If an enrichment run detects an accuracy drop larger than `5` percentage points (`> 0.05`), fall back automatically to Tier 2 human review so stale SOPs never overwrite certified definitions.

## Grounding Cryptic Columns with `data/knowledge_signals/`

The workshop ships four synthetic SOP documents inside `data/knowledge_signals/` (uploaded to GCS as `gs://<bucket>/knowledge_signals/*` by `infra/bootstrap_knowledge_catalog.py`):

| SOP File | Target Vertical & Tables | Ambiguity Resolved |
| :--- | :--- | :--- |
| `fintech_delinquency_dictionary.md` | FinTech (`fintech_loan_ledger`) | Decodes `dpd_bkt_cd` (`B0`–`B4`), `int_accr_bp / 10000.0`, `woff_flg`, and default vs. 30+ DPD |
| `insurance_loss_ratio_sop.md` | Insurance (`ins_policy_master`, `ins_claims_txn`) | Defines `(paid_loss_usd + ibnr_reserve_usd - subrogation_usd) / earned_premium_usd` and freshness gate |
| `healthcare_readmission_policy.md` | Healthcare Ops (`hc_encounters`, `hc_readmission_flags`) | Excludes `is_planned_transfer = TRUE` and `discharge_code IN ('AMA', 'EXPIRED', 'HOSPICE')` |
| `retail_net_realized_margin_sop.pdf` | Retail (`retail_fct_orders_certified`) | Marks `tmp_retail_revenue_dump_v2` deprecated, excludes `Cancelled`/`Returned`, flags PII block |

## Building a `DATA_DOCUMENTATION` Scan in Python

In `google-cloud-dataplex==2.22.0`, `dataplex_v1.DataDocumentationSpec` exposes two fields: `catalog_publishing_enabled` (`bool`) and `generation_scopes` (repeated `DataDocumentationSpec.GenerationScope`: `ALL`, `TABLE_AND_COLUMN_DESCRIPTIONS`, or `SQL_QUERIES`).

```python
from google.cloud import dataplex_v1

doc_scan = dataplex_v1.DataScan(
    display_name="FinTech Loan Ledger — Data Documentation",
    data=dataplex_v1.DataSource(
        resource=(
            "//bigquery.googleapis.com/projects/your-gcp-project-id"
            "/datasets/kc_ai_workshop/tables/fintech_loan_ledger"
        )
    ),
    execution_spec=dataplex_v1.DataScan.ExecutionSpec(
        trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand())
    ),
    data_documentation_spec=dataplex_v1.DataDocumentationSpec(
        catalog_publishing_enabled=False,  # Keep drafts in review until grounded!
        generation_scopes=[
            dataplex_v1.DataDocumentationSpec.GenerationScope.TABLE_AND_COLUMN_DESCRIPTIONS,
            dataplex_v1.DataDocumentationSpec.GenerationScope.SQL_QUERIES,
        ],
    ),
)
```

## Monitoring Insights Token Usage & Preview Boundaries

- **Token observability:** Track `DATA_DOCUMENTATION` and insight generation consumption in Cloud Monitoring / Cloud Logging (`monitor-insights-token-usage`) before enabling wide scheduled scans across thousands of tables.
- **Compliance boundary (Preview):** Enrichment Tasks are a Preview feature without CMEK support; do not attach unredacted regulated documents or raw PII datasets as enrichment inputs.

## Step-by-Step Walkthrough

```bash
# Offline plan & validation: builds DataDocumentationSpec, inspects SOP signals, chunks batches
uv run python 03_data_quality_profiling_insights_and_lineage/03.3_data_documentation_insights_and_enrichment_tasks/demo.py --print-plan
uv run python 03_data_quality_profiling_insights_and_lineage/03.3_data_documentation_insights_and_enrichment_tasks/demo.py --dry-run

# Live run: validates & creates a temporary DATA_DOCUMENTATION scan and deletes it in finally:
uv run python 03_data_quality_profiling_insights_and_lineage/03.3_data_documentation_insights_and_enrichment_tasks/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 03_data_quality_profiling_insights_and_lineage/03.3_data_documentation_insights_and_enrichment_tasks/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Setting `catalog_publishing_enabled=True` on Tier 1 ungrounded scans:** Publishing unreviewed descriptions onto `fintech_loan_ledger` risks labeling `int_accr_bp` as dollars or percentage points instead of basis points (`1 / 10000`). **Guardrail:** Default `catalog_publishing_enabled=False` until SOP signals are attached and accuracy stays within `<= 5pp` of human stewards.
- **Break-It 2 — Feeding conflicting SOP versions into GCS `knowledge_signals/`:** Keeping both `sop_v1_old.md` and `sop_v2_final.md` in the same prefix causes oscillating enrichment proposals across runs. **Guardrail:** Store only the active, version-controlled SOP bundle in the enrichment prefix and archive superseded documents under a separate excluded folder.
- **Break-It 3 — Exceeding `500` target resources or `250` proposals per review batch:** Large single tasks hit service limits or cause steward rubber-stamping (approval fatigue destroys the `<= 5pp` guard). **Guardrail:** Partition enrichment tasks by business domain (`<= 500` resources) and slice steward queues to `<= 250` proposals per batch.
- **Break-It 4 — Expecting synchronous completion:** Enrichment tasks typically take **`20–60 min`** because they retrieve SOP context and score proposals across hundreds of tables. **Guardrail:** Trigger enrichment asynchronously on a weekly or schema-change cadence, never inside a blocking PR check.
- **Break-It 5 — Attaching regulated or CMEK-mandated files to Preview Enrichment Tasks:** Preview Enrichment Tasks do not support CMEK. **Guardrail:** Restrict enrichment sources to approved non-PII governance documents and track token usage via Cloud Monitoring.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook inspecting `DataDocumentationSpec`, SOP snippets, and Tier 2 vs. Tier 3 drift rollback | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first CLI building draft documentation scans and validating Enrichment Task manifests | `uv run python demo.py --dry-run` |
| `exercise.py` | Learner stubs: `partition_enrichment_resources`, `chunk_proposal_batches`, `recommend_maturity_tier` | Implement the `500`-resource, `250`-proposal, and `85%` / `<= 5pp` guards |
| `solution.py` | Reference solution testing 1,120-resource chunking, 610-proposal batching, and all 4 maturity tiers | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and outputs:

- `documentation_scan.catalog_publishing_enabled: false` (drafts held for review) with scopes `TABLE_AND_COLUMN_DESCRIPTIONS` and `SQL_QUERIES`.
- `enrichment_manifest.target_count: 9` certified tables, `max_proposals_per_batch: 250`, `expected_runtime_minutes: "20-60"`, `cmek_supported_in_preview: false`, and all 4 local SOP files discovered in `data/knowledge_signals/`.
- Tier 3 `auto_publish_decisions_tier3`: `int_accr_bp` (`confidence=0.93`, `3.0pp` delta) receives `AUTO_PUBLISH`, while ungrounded `prod_seg_cd` (`confidence=0.78`) stays in `HUMAN_REVIEW`.

### Steward Audit Sampling Cadence

Before graduating a domain from Tier 2 (**Grounded**) to Tier 3 (**Automated**), draw a stratified random sample of at least 30 proposals covering code columns, monetary units, and join keys. Have a domain steward score factual correctness blind against the SOP bundle; only flip auto-publish on after two consecutive runs keep `(A_human - A_auto) <= 5pp`.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Structured data insights overview | [Data insights for structured data](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data) |
| Generating & publishing insights | [Generate data insights for structured data](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-insights-structured-data) |
| Enrichment tasks architecture & tiers | [About enrichment tasks](https://docs.cloud.google.com/knowledge-catalog/docs/about-enrichment-tasks) |
| Creating enrichment tasks | [Create enrichment tasks](https://docs.cloud.google.com/knowledge-catalog/docs/create-enrichment-tasks) |
| Managing enrichment tasks | [Manage enrichment tasks](https://docs.cloud.google.com/knowledge-catalog/docs/manage-enrichment-tasks) |
| Managing enrichment runs & batches | [Manage enrichment runs](https://docs.cloud.google.com/knowledge-catalog/docs/manage-enrichment-runs) |
| Monitoring insights token usage | [Monitor insights token usage](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
