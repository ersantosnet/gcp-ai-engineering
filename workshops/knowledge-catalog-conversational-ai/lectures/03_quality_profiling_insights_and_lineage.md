# Lecture 03 — Profiling, Auto Data Quality, Insights & Streaming Lineage

**Module:** [03 — Data Quality, Profiling, Insights & Lineage](../03_data_quality_profiling_insights_and_lineage/README.md) · **Companion Labs:** `03.1`–`03.4` · **ADR:** [ADR-03](../architectures/03_adr_dq_profiling_and_lineage.md) · **Cheatsheet:** [03 — Auto DQ, Profiling & Lineage](../cheatsheets/03_auto_dq_profiling_and_lineage.md) · **Estimated Study Time:** 65 minutes

Syntactically correct SQL bound to the right glossary term still produces confident, executive-facing hallucinations if the underlying partition stopped loading six weeks ago, if an upstream ETL job wrote `NULL`s into a financial column, or if a staging view quietly copied customer email addresses downstream. This chapter builds Knowledge Catalog's **trust and observability plane** across four tightly coupled pillars: structured and unstructured **Data Profiling** (`DataProfileSpec`), declarative **Auto Data Quality** rules-as-code acting as a `0 B` AI circuit breaker, AI-generated **Data Documentation** and four-tier **Enrichment Tasks**, and multi-hop **Data Lineage** (`SearchLineageStreaming` plus **OpenLineage v1**).

## Learning Objectives

After studying this chapter and completing Lessons `03.1` through `03.4`, you will be able to:

1. Select between `STANDARD`, `DataProfileSpec.Mode.LIGHTWEIGHT`, and `UNSTRUCTURED` (REST v1 fallback producing `graph-profile` aspects over `kc_ai_workshop.obj_governance_sops`) profiling modes and attribute scan compute cleanly via `DataScan.execution_identity`.
2. Author and offline-validate seven-dimension Auto Data Quality YAML specifications (`<= 1,000` rules/scan, `${data()}` SQL assertions) with `dataplex_v1.DataQualitySpec.from_json`, then wire failing scorecards on `ins_claims_txn` into a fail-closed `0 B` AI circuit breaker.
3. Configure `DATA_DOCUMENTATION` scans (`DataDocumentationSpec`), budget `billableTokenUsage` accurately when `thoughtsTokenCount` is billed at the output token rate, and design four-tier **Enrichment Tasks** obeying the `85%` confidence and `<= 5pp` accuracy auto-publish thresholds.
4. Contrast single-hop `SearchLinks` against multi-hop `SearchLineageStreaming` (`<= 100` hops), emit `< 5 MB` **OpenLineage v1** events, classify `EXACT_COPY` vs. `OTHER` column dependencies on `stg_pii_leak_demo`, and architect around Data Lineage's `30-day` retention and non-CMEK limits.

## First-Principles Mental Model

Static metadata (schemas, aspect templates, glossaries) answers *"what is this table supposed to be?"* Dynamic observability metadata answers *"what is actually inside this table right now, and how did it get here?"* Every AI agent requires four sequential trust signals before synthesizing a business number:

1. **Distributional Shape (Profiling):** What are the null rates, cardinalities, value ranges, top categories, and — for unstructured GCS documents — extracted entity-relationship graphs (`graph-profile`)?
2. **Contract Verification (Auto Data Quality):** Did today's rows pass machine-checked assertions across completeness, uniqueness, validity, accuracy, consistency, integrity, and freshness?
3. **Human-Readable Semantics (Insights & Enrichment):** Are cryptic columns like `dpd_bkt_cd` and `int_accr_bp` documented using statistical profiles plus authoritative SOP documents — and gated by human review when confidence falls short?
4. **Provenance & Blast Radius (Data Lineage):** Did a restricted source column (`kc_banking_customers_pii.email_address`) propagate untouched into an analytics view (`stg_pii_leak_demo.contact_email`), and which downstream dashboards break if a schema changes?

```mermaid
flowchart LR
    BQ["BigQuery Tables (kc_ai_workshop)"] --> P1["DataProfileSpec (STANDARD / LIGHTWEIGHT)"]
    GCS["GCS ObjectTable (obj_governance_sops)"] --> P2["REST v1 DataScan (UNSTRUCTURED -> graph-profile)"]
    BQ --> DQ["Auto Data Quality (7 Dimensions, <= 1,000 Rules)"]
    P1 --> DOC["DATA_DOCUMENTATION & Enrichment Tasks (4 Tiers)"]
    SOP["GCS SOPs (data/knowledge_signals)"] --> DOC
    BQ --> LIN["datalineage.googleapis.com (Streaming <= 100 Hops)"]
    OL["External Pipelines (OpenLineage v1, < 5 MB)"] --> LIN

    DQ -->|"catalogPublishingEnabled -> scorecard"| GATE["Layer 1 Metadata Gate (check_metadata_gate)"]
    LIN -->|"EXACT_COPY PII detection"| GATE
    GATE -->|"dq_passed=False (ins_claims_txn) or PII leak"| STOP["Fail Closed (0 B Billed)"]
    GATE -->|"Verified & Clean"| CTX["lookup_context -> Conversational Agent"]
    DOC --> CTX
    P2 --> CTX
```

Notice how **profiling feeds documentation**, **Auto DQ and lineage feed the pre-execution safety gate**, and **only verified assets reach `lookup_context`**. Separating observation from gating ensures that a single failed freshness rule halts every downstream chatbot, MCP tool, and BI agent automatically without modifying prompt code.

## Data Profiling: `STANDARD`, `LIGHTWEIGHT` & `UNSTRUCTURED`

Running full-column distributional statistics across a petabyte warehouse burns unnecessary compute, yet skipping profiling leaves agents blind to null skew, unexpected enum values, and unstructured PDF repositories. Knowledge Catalog provides three distinct profiling modes under `DataScan` (`DataScanServiceClient`).

### Comparing the Three Profiling Modes

| Attribute | `STANDARD` | `Mode.LIGHTWEIGHT` (Preview) | `UNSTRUCTURED` (Preview) |
| :--- | :--- | :--- | :--- |
| **Target Data** | BigQuery tables & BigLake structured tables | Large/wide BigQuery tables needing fast triage | BigLake **ObjectTables** over GCS files (PDF, Markdown, docs) |
| **SDK Support (`google-cloud-dataplex==2.22.0`)** | Native `dataplex_v1.DataProfileSpec` | Native `DataProfileSpec.Mode.LIGHTWEIGHT` | **`UnstructuredDataProfileSpec` absent**; use **REST v1 fallback** |
| **Computed Signals** | Null/distinct ratios, min/max/mean/std, quartiles, top-N frequencies, string lengths | Compact low-cost structural & baseline profile statistics | Document topics, entities, and **`graph-profile`** aspect metadata |
| **Cost & Latency Profile** | Moderate–high (tune with `sampling_percent` & `row_filter`) | Low (designed for broad estate-wide sweeps) | Scales with document count, size, and multimodal extraction work |
| **Catalog Output** | `data-profile` aspect + optional BigQuery export table | Lightweight profile aspect + optional BigQuery export | **`graph-profile`** aspect + optional BigQuery export |
| **Workshop Target** | `kc_ai_workshop.retail_fct_orders_certified` | Wide/high-churn staging tables | `kc_ai_workshop.obj_governance_sops` (`data/knowledge_signals/`) |

### Unified Billing & Least Privilege with `DataScan.execution_identity`

Historically, managed `DataScan` jobs executed solely under the project's Google-managed Dataplex service agent (`service-<PROJECT_NUMBER>@gcp-sa-dataplex.iam.gserviceaccount.com`), mixing scan compute across departments and requiring broad dataset access on a single shared identity. Setting **`DataScan.execution_identity`** binds a scan to a dedicated, least-privilege execution identity (or domain service account), solving two enterprise requirements:

1. **Chargeback & FinOps Unification:** BigQuery compute charges, reservation routing, and Cloud Audit Log entries attribute cleanly to the owning vertical's identity and project.
2. **Domain Blast-Radius Isolation:** The Retail profiling scan holds `roles/bigquery.dataViewer` strictly on Retail datasets and cannot read FinTech or `RESTRICTED_PII` banking tables even if misconfigured.

### Native Python SDK: `STANDARD` and `Mode.LIGHTWEIGHT`

```python
from google.cloud import dataplex_v1

from kc_ai_lab.config import load_config

cfg = load_config()
client = dataplex_v1.DataScanServiceClient()

resource = (
    f"//bigquery.googleapis.com/projects/{cfg.project_id}"
    f"/datasets/{cfg.bq_dataset}/tables/retail_fct_orders_certified"
)

# Choose STANDARD for certified GOLD tables or Mode.LIGHTWEIGHT for broad sweeps.
lightweight_profile = dataplex_v1.DataScan(
    display_name="Retail Certified Orders — Lightweight Profile",
    description="Cost-bounded profile feeding AI catalog context.",
    labels={"workshop": "kc-ai", "lesson": "03-1", "domain": "retail"},
    data=dataplex_v1.DataSource(resource=resource),
    execution_spec=dataplex_v1.DataScan.ExecutionSpec(
        trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand()),
    ),
    data_profile_spec=dataplex_v1.DataProfileSpec(
        sampling_percent=25.0,
        row_filter="order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 90 DAY)",
        mode=dataplex_v1.DataProfileSpec.Mode.LIGHTWEIGHT,
        catalog_publishing_enabled=True,
        exclude_fields=dataplex_v1.DataProfileSpec.SelectedFields(
            field_names=["user_id"]  # Avoid profiling high-cardinality surrogate keys
        ),
    ),
)

op = client.create_data_scan(
    parent=f"projects/{cfg.project_id}/locations/{cfg.resource_region}",
    data_scan=lightweight_profile,
    data_scan_id="kc-ai-retail-orders-profile-lw",
)
op.result(timeout=180)
```

Notice two practical FinOps levers inside `DataProfileSpec`: **`sampling_percent`** (for example `10.0`–`25.0` on multi-million-row tables) and **`row_filter`** (restricting scans to the active partition window so BigQuery partition pruning eliminates cold history), plus **`exclude_fields`** to skip surrogate identifiers or free-text blobs. On small certified tables like `kc_ai_workshop.retail_fct_orders_certified` (`500` rows), `sampling_percent=100.0` keeps statistics exact with zero extra cost because BigQuery already bills the `10 MiB` per-table minimum.

### REST v1 Fallback: `UNSTRUCTURED` Profiling (`graph-profile`)

In `google-cloud-dataplex==2.22.0`, `UnstructuredDataProfileSpec` is **absent** from the generated Python protobuf client even though the Dataplex REST v1 API documents unstructured profiling. Rather than fabricating nonexistent SDK attributes, [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py#L275-L300) constructs an explicit, validated REST v1 request targeting `kc_ai_workshop.obj_governance_sops` (a BigLake ObjectTable pointing at `gs://<bucket>/knowledge_signals/` containing our PDF and Markdown SOPs):

```python
from kc_ai_lab.catalog_ops import (
    build_unstructured_profile_rest_request,
    invoke_dataplex_rest_v1,
)
from kc_ai_lab.config import load_config

cfg = load_config()

# BigLake ObjectTable wrapping data/knowledge_signals/ SOP PDFs and Markdown docs.
object_table = (
    f"//bigquery.googleapis.com/projects/{cfg.project_id}"
    f"/datasets/{cfg.bq_dataset}/tables/obj_governance_sops"
)

req_spec = build_unstructured_profile_rest_request(
    project_id=cfg.project_id,
    location=cfg.resource_region,
    scan_id="kc-ai-sop-unstructured-profile",
    object_table_resource=object_table,
    execution_identity=f"kc-ai-scan@{cfg.project_id}.iam.gserviceaccount.com",
)
# req_spec["url"] -> "https://dataplex.googleapis.com/v1/projects/.../locations/us-central1/dataScans?dataScanId=kc-ai-sop-unstructured-profile"
# req_spec["json"]["dataProfileSpec"]["mode"] -> "UNSTRUCTURED"

# Execute live only after pre-flight passes and ObjectTable exists:
# result = invoke_dataplex_rest_v1(req_spec, cfg)
```

Before creating the scan, ensure the BigLake ObjectTable exists using a Cloud Resource connection (`cfg.connection_fqn`) whose service account holds `roles/storage.objectViewer` on the SOP prefix:

```sql
CREATE OR REPLACE EXTERNAL TABLE `kc_ai_workshop.obj_governance_sops`
WITH CONNECTION `your-gcp-project-id.US.kc_ai_conn`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://your-gcp-project-id-kc-ai-workshop/knowledge_signals/*']
);
```

When an `UNSTRUCTURED` scan finishes, Knowledge Catalog publishes a **`graph-profile`** aspect summarizing extracted concepts, entities, and document cross-references directly onto the ObjectTable's catalog entry, making unstructured SOP corpora searchable alongside structured BigQuery facts.

## Auto Data Quality: Rules-as-Code & Circuit Breakers

Profiling describes *what is*; **Auto Data Quality** (`DataQualitySpec`) tests *what must be true*. A single Auto Data Quality `DataScan` evaluates up to **`1,000` declarative rules** distributed across **seven standard quality dimensions**, exports row-level failure records to BigQuery when needed, and publishes a pass/fail **`data-quality-scorecard`** aspect straight onto the table's Knowledge Catalog entry (`catalogPublishingEnabled: true`).

### The Seven Auto Data Quality Dimensions

[`data/dq_rules/retail_fct_orders_certified.yaml`](../data/dq_rules/retail_fct_orders_certified.yaml) exercises every single dimension on `retail_fct_orders_certified`:

| # | Dimension | Rule Type Used in Workshop | Concrete Assertion on `retail_fct_orders_certified` | Failure Mode Caught |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **`COMPLETENESS`** | `nonNullExpectation` | `order_id` non-null (`threshold: 1.0`) | Missing keys or broken upstream joins writing `NULL`. |
| 2 | **`UNIQUENESS`** | `uniquenessExpectation` | `order_id` unique (`threshold: 1.0`) | Duplicate ETL loads (catches `tmp_retail_revenue_dump_v2`). |
| 3 | **`VALIDITY`** | `setExpectation` | `status IN ('Complete','Processing','Cancelled','Returned')` | Unmapped enum codes (`'VOID'`, `'refunded'`). |
| 4 | **`ACCURACY`** | `rangeExpectation` | `sale_price >= 0.01` (`strictMinEnabled: false`) | Negative or zero pricing glitches. |
| 5 | **`CONSISTENCY`** | `rowConditionExpectation` | `ABS(net_amount - ROUND(sale_price * quantity, 2)) <= 0.02` | Formula drift between base and derived columns. |
| 6 | **`INTEGRITY`** | `sqlAssertion` (`${data()}`) | Zero rows where `product_id IS NULL OR product_id <= 0` | Orphan foreign keys breaking dimension joins. |
| 7 | **`FRESHNESS`** | `sqlAssertion` (`${data()}`) | `MAX(order_date)` within `14` days of `CURRENT_DATE()` | Silently stalled Airflow/Dataform ingestion DAGs. |

Beyond inline rules, platform teams can define reusable **rule templates** (`template_reference`) or adopt built-in **system rule templates** so every vertical enforces identical null, regex, and freshness contracts without copy-pasting YAML.

### Understanding `${data()}` in `sqlAssertion` Rules

Custom `sqlAssertion` rules follow **violation-query semantics**: the rule **PASSES** if and only if the SQL statement returns **zero rows**, and **FAILS** if it returns one or more rows. Always reference the scanned table (including any active `row_filter` or `sampling_percent` scope) through the **`${data()}`** macro instead of hardcoding a table name — that keeps the exact same YAML file portable across `dev`, `staging`, and `prod` projects.

Examine the deliberate DQ trap specification in [`data/dq_rules/ins_claims_txn.yaml`](../data/dq_rules/ins_claims_txn.yaml):

```yaml
samplingPercent: 100.0
catalogPublishingEnabled: true
rules:
  - name: paid-loss-complete
    description: Fails intentionally on synthetic ins_claims_txn NULL rows to trigger AI trust gate.
    column: paid_loss_usd
    dimension: COMPLETENESS
    threshold: 0.99
    nonNullExpectation: {}
  - name: claims-partition-freshness
    description: Fails intentionally when loss_date trails CURRENT_DATE() by more than 14 days.
    dimension: FRESHNESS
    threshold: 1.0
    sqlAssertion:
      sqlStatement: "SELECT 1 FROM (SELECT MAX(loss_date) AS max_dt FROM ${data()}) WHERE max_dt < DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)"
  - name: subrogation-non-negative
    description: Subrogation recoveries cannot be negative.
    column: subrogation_usd
    dimension: VALIDITY
    threshold: 1.0
    rangeExpectation:
      minValue: "0"
      strictMinEnabled: false
```

Trace `ins_claims_txn` from [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql#L165-L178) mathematically:

- Total rows: `240` (`id = 1..240`).
- `paid_loss_usd` is `NULL` whenever `MOD(id, 12) = 0` -> exactly `240 / 12 = 20` `NULL` rows.
- Observed completeness ratio: `(240 - 20) / 240 = 0.9167` (`91.67%`), failing `threshold: 0.99`!
- `loss_date = DATE_SUB(CURRENT_DATE(), INTERVAL 45 + MOD(id, 90) DAY)` -> `MAX(loss_date)` is **`45` days stale**, so `claims-partition-freshness` returns `1` row and **FAILS**!
- `subrogation_usd = ROUND(MOD(id * 31, 400), 2)` -> always in `[0, 399]`, so `subrogation-non-negative` **PASSES** (`1.0`).

Overall scorecard outcome: **`2` of `3` rules failed -> `dq_passed = False`**.

### Offline Protobuf CI Validation + `0 B` Circuit Breaker

Validate every YAML rule file in PR CI with `dataplex_v1.DataQualitySpec.from_json` (zero GCP credentials or spend needed), then wire the published scorecard verdict into `kc_ai_lab.safety.check_metadata_gate`:

```python
import json
from pathlib import Path

import yaml
from google.cloud import dataplex_v1

from kc_ai_lab.safety import check_metadata_gate

# 1. Fail fast in CI if any YAML key or rule schema violates Dataplex protobufs.
raw_spec = yaml.safe_load(Path("data/dq_rules/ins_claims_txn.yaml").read_text(encoding="utf-8"))
dq_proto = dataplex_v1.DataQualitySpec.from_json(json.dumps(raw_spec))
assert len(dq_proto.rules) <= 1000, "Auto DQ enforces <= 1,000 rules per DataScan."

# 2. Enforce Layer 1 pre-execution circuit breaker before generating or running SQL.
verdict = check_metadata_gate(
    table="kc_ai_workshop.ins_claims_txn",
    sensitivity="INTERNAL",
    tier="SILVER",
    is_certified=True,
    dq_passed=False,  # Read from published data-quality-scorecard aspect
)
print(verdict.allowed, verdict.stage, verdict.bytes_billed, verdict.reason)
# False metadata_block 0 Auto Data Quality scorecard failed for 'kc_ai_workshop.ins_claims_txn'.
```

Look at the user-facing contrast: instead of silently under-reporting **Incurred Loss Ratio** (because SQL `SUM(paid_loss_usd)` skips the `20` `NULL` rows and reads `45`-day-old claims), the agent returns a clear explanation citing the failed `COMPLETENESS` (`91.67% < 99%`) and `FRESHNESS` (`45d > 14d`) checks while incurring **`0 B`** of BigQuery scan charges.

You can also reproduce the exact scorecard calculation directly in GoogleSQL before scheduling a scan:

```sql
-- Local SQL verification mirroring data/dq_rules/ins_claims_txn.yaml.
SELECT
  COUNT(*) AS total_rows,
  COUNT(paid_loss_usd) AS non_null_paid_loss,
  ROUND(SAFE_DIVIDE(COUNT(paid_loss_usd), COUNT(*)), 4) AS completeness_ratio,
  MAX(loss_date) AS latest_loss_date,
  DATE_DIFF(CURRENT_DATE(), MAX(loss_date), DAY) AS staleness_days,
  COUNTIF(subrogation_usd < 0) AS negative_subrogation_rows,
  (
    SAFE_DIVIDE(COUNT(paid_loss_usd), COUNT(*)) >= 0.99
    AND MAX(loss_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)
    AND COUNTIF(subrogation_usd < 0) = 0
  ) AS dq_passed
FROM `kc_ai_workshop.ins_claims_txn`;
```

For foundational intuition on missingness mechanisms (MCAR, MAR, MNAR) and how silent `NULL` exclusion biases averages and sums, consult [03 · Missingness and Data Quality](../../../learning/01-exploratory-data-analysis/03_missingness_and_data_quality.ipynb) and [02 · Distributions, Outliers and Transformations](../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb).

## `DATA_DOCUMENTATION` Scans & Enrichment Tasks

Legacy tables like `fintech_loan_ledger` arrive with columns named `dpd_bkt_cd`, `int_accr_bp`, and `woff_flg`. Asking domain stewards to manually type descriptions for 50,000 warehouse columns guarantees empty catalogs. Knowledge Catalog automates draft generation through two complementary capabilities: table-level **`DATA_DOCUMENTATION` scans** (structured Data Insights) and multi-asset, document-grounded **Enrichment Tasks** (Preview).

### Configuring Draft-Only `DATA_DOCUMENTATION` Scans

A `DATA_DOCUMENTATION` scan (`dataplex_v1.DataDocumentationSpec`) inspects a table's schema, existing profile statistics, and query patterns to generate table descriptions, column descriptions, and sample analytical SQL queries (`GenerationScope.TABLE_AND_COLUMN_DESCRIPTIONS` and `GenerationScope.SQL_QUERIES`). Always default `catalog_publishing_enabled=False` on initial runs so stewards inspect drafts before promoting them to production entries:

```python
from google.cloud import dataplex_v1

from kc_ai_lab.config import load_config

cfg = load_config()

doc_scan = dataplex_v1.DataScan(
    display_name="FinTech Loan Ledger — Data Documentation",
    description="Generates draft descriptions and exploratory SQL for steward review.",
    labels={"workshop": "kc-ai", "lesson": "03-3"},
    data=dataplex_v1.DataSource(
        resource=(
            f"//bigquery.googleapis.com/projects/{cfg.project_id}"
            f"/datasets/{cfg.bq_dataset}/tables/fintech_loan_ledger"
        )
    ),
    execution_spec=dataplex_v1.DataScan.ExecutionSpec(
        trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand()),
    ),
    data_documentation_spec=dataplex_v1.DataDocumentationSpec(
        catalog_publishing_enabled=False,  # Draft-only until steward approval
        generation_scopes=[
            dataplex_v1.DataDocumentationSpec.GenerationScope.TABLE_AND_COLUMN_DESCRIPTIONS,
            dataplex_v1.DataDocumentationSpec.GenerationScope.SQL_QUERIES,
        ],
    ),
)
```

### The Four Enrichment Task Maturity Tiers (Preview)

Schema-only AI documentation cannot guess that `dpd_bkt_cd = 'B4'` means `90+ days past due` or that `B2` starts at `30 days`. **Enrichment Tasks** ground generation in external **knowledge signals** — such as our four SOP documents under `data/knowledge_signals/` (`fintech_delinquency_dictionary.md`, `healthcare_readmission_policy.md`, `insurance_loss_ratio_sop.md`, and `retail_net_realized_margin_sop.pdf`) — and progress through **four maturity tiers**:

| Tier | Name | Grounding Inputs | Publishing Policy | Operational Fit |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Basic** | Physical schema + data profile only | Human reviews every draft | Rapid cold-start labeling for self-explanatory tables. |
| **2** | **Grounded** | Schema + profile + external SOPs / dictionaries (`data/knowledge_signals/`) | Human reviews grounded proposals with source citations | Cryptic legacy schemas (`dpd_bkt_cd`, `int_accr_bp`, `woff_flg`). |
| **3** | **Automated** | Grounded signals + scheduled runs across scoped domains | Auto-publish *only* when meeting confidence & accuracy gates | Mature domains with verified golden evaluation sets. |
| **4** | **Self-learning** | Automated loop + steward accept/reject feedback + query history | Continuous calibration & regression-checked updates | Enterprise catalog operating at steady-state scale. |

### Operational Limits & Auto-Publish Guardrails

Do **not** enable blind auto-publishing on Enrichment Tasks. Unreviewed hallucinations written into catalog descriptions are *worse* than empty descriptions because downstream LLMs trust catalog text as ground truth ("poisoned context amplification"). Enforce both the service scale limits and the statistical promotion gate encoded in Lesson `03.3`:

| Guardrail / Bound | Value | Engineering Purpose |
| :--- | :---: | :--- |
| **Max target resources / task** | **`500`** tables/views | Partition larger estates by Data Domain ([Lecture 04](04_domains_products_and_event_governance.md)). |
| **Expected run window** | **`20–60` minutes** | Run asynchronously via CI/scheduler; never block interactive requests. |
| **Max proposals / batch** | **`250`** proposals | Keeps human steward review queues actionable without rubber-stamping fatigue. |
| **Minimum auto-publish confidence** | **`>= 85%` (`0.85`)** | Routes proposals below `0.85` straight to the human review queue (`NEEDS_REVIEW`). |
| **Maximum accuracy drop** | **`<= 5pp` (`0.05`)** | Halts automated rollout if golden-set NL2SQL accuracy regresses by more than 5 percentage points. |

```python
MIN_AUTO_PUBLISH_CONFIDENCE = 0.85
MAX_ACCURACY_DROP_PP = 0.05


def evaluate_auto_publish(
    confidence: float,
    baseline_accuracy: float,
    candidate_accuracy: float,
    *,
    has_sop_citation: bool,
) -> tuple[str, str]:
    """Gate Enrichment Task proposals using 85% confidence and <= 5pp accuracy guards."""
    accuracy_drop = baseline_accuracy - candidate_accuracy
    if accuracy_drop > MAX_ACCURACY_DROP_PP:
        return ("BLOCK_ROLLOUT", f"Golden accuracy dropped {accuracy_drop*100:.1f}pp (> 5.0pp cap).")
    if not has_sop_citation:
        return ("NEEDS_REVIEW", "Missing grounding citation from approved knowledge_signals SOP.")
    if confidence < MIN_AUTO_PUBLISH_CONFIDENCE:
        return ("NEEDS_REVIEW", f"Confidence {confidence:.2f} below 0.85 auto-publish threshold.")
    return ("AUTO_PUBLISH", f"Confidence {confidence:.2f} >= 0.85 with SOP citation and stable eval.")
```

## Data Lineage, `SearchLineageStreaming` & OpenLineage v1

When a regulator asks *"where did customer email addresses land over the last two weeks?"* or an analytics engineer prepares to rename `unit_cost`, manual SQL grepping fails across views, scheduled queries, dbt models, and Spark batches. Knowledge Catalog integrates with the **Data Lineage API** (`datalineage.googleapis.com`, Python client `google-cloud-datacatalog-lineage==0.7.1`) to record a directed graph of **Processes** -> **Runs** -> **LineageEvents** -> **Links** (at both table and column level).

### Single-Hop `SearchLinks` vs. Multi-Hop `SearchLineageStreaming`

BigQuery automatically records lineage for tables, views, CTAS, `INSERT`, `MERGE`, and `COPY` jobs once `datalineage.googleapis.com` is enabled. Querying that graph offers two very different RPCs:

| Dimension | `LineageClient.search_links` | `LineageClient.search_lineage_streaming` |
| :--- | :--- | :--- |
| **Graph Depth** | **Single hop (`1`)** — requires manual client-side BFS loop | **Multi-hop server-side traversal (up to `100` hops)** |
| **Regional Scope** | Single `parent` location per call | **Multi-region** via `locations=[...]` in one stream |
| **Column Dependency Filter** | Inspects returned edges post-fetch | Native filtering on **`DependencyType.EXACT_COPY`** vs. **`OTHER`** |
| **Transport** | Unary paginated response | Server-streaming RPC (low memory, incremental output) |
| **Cycle & Fan-Out Safety** | Caller must maintain `visited` set and depth cap | Built-in `max_depth` (`1..100`) and `max_results` limits |
| **Best Used For** | Quick immediate upstream/downstream lookup | Automated PII blast-radius traces & deep impact analysis |

### `EXACT_COPY` vs. `OTHER` on `kc_ai_workshop.stg_pii_leak_demo`

Look at the deliberate lineage trap view in [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql#L241-L252):

```sql
CREATE OR REPLACE VIEW `kc_ai_workshop.stg_pii_leak_demo` AS
SELECT
  b.acct_id,
  b.eod_bal_usd,
  b.tier_cd,
  c.email_address AS contact_email
FROM `kc_ai_workshop.fintech_acct_balances` AS b
INNER JOIN `kc_ai_workshop.kc_banking_customers_pii` AS c
  ON b.acct_id = c.acct_id;
```

Even though the view renamed `email_address` to `contact_email` and placed it alongside non-PII deposit balances (`eod_bal_usd`, `tier_cd`), column-level lineage classifies the edge differently depending on how the expression transforms the value:

```mermaid
flowchart LR
    SRC["kc_banking_customers_pii.email_address (RESTRICTED_PII)"] -->|"EXACT_COPY (direct alias)"| LEAK["stg_pii_leak_demo.contact_email (UNMASKED PII LEAK!)"]
    SRC -->|"OTHER (SHA256 / domain split / aggregation)"| SAFE["mart_email_domains.domain_count (Transformed)"]
    BAL["fintech_acct_balances.eod_bal_usd (CONFIDENTIAL)"] -->|"EXACT_COPY"| LEAK_B["stg_pii_leak_demo.eod_bal_usd"]
```

- **`DependencyType.EXACT_COPY`** flags direct projections, renames (`c.email_address AS contact_email`), `UNION ALL` passthroughs, and `COALESCE` passthroughs where raw PII survives unchanged — **highest-severity alert** triggering immediate Layer 1 metadata quarantine!
- **`DependencyType.OTHER`** covers transformed, aggregated, hashed (`SHA256`), substring-extracted, or filter-derived dependencies. Security teams still audit `OTHER` edges (for example, `CONCAT(email_address, '')` or reversible Base64 encoding still exposes PII), yet separating `EXACT_COPY` cuts false-positive alert fatigue dramatically during triage.

### Streaming Upstream PII Trace in Python

```python
from google.cloud import datacatalog_lineage_v1 as lineage_v1

from kc_ai_lab.config import load_config

cfg = load_config()
client = lineage_v1.LineageClient()

target_fqn = f"bigquery:{cfg.project_id}.{cfg.bq_dataset}.stg_pii_leak_demo"

request = lineage_v1.SearchLineageStreamingRequest(
    parent=f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}",
    locations=[cfg.dataplex_entry_location],
    root_criteria=lineage_v1.SearchLineageStreamingRequest.RootCriteria(
        entities=[
            lineage_v1.EntityReference(
                fully_qualified_name=target_fqn,
                field="contact_email",
            )
        ]
    ),
    direction=lineage_v1.SearchLineageStreamingRequest.Direction.UPSTREAM,
    max_depth=100,       # Hard streaming traversal cap: 1..100 hops
    max_results=500,
    dependency_types=[lineage_v1.DependencyType.EXACT_COPY],
)

for chunk in client.search_lineage_streaming(request=request):
    for link in chunk.links:
        print(
            f"{link.source.fully_qualified_name}.{link.source.field} "
            f"--> {link.target.fully_qualified_name}.{link.target.field}"
        )
```

### Custom OpenLineage v1 Ingestion (`5 MB` Hard Cap)

BigQuery, Dataflow, Cloud Composer, and Dataproc emit lineage natively, yet external orchestrators (`dbt Core`, custom Python ETL, third-party SaaS jobs) require explicit ingestion. Calling **`LineageClient.process_open_lineage_run_event`** submits a standard **OpenLineage v1** `RunEvent` JSON payload (as a `google.protobuf.struct_pb2.Struct`).

Every event is bounded by a **`5 MB` (`5,242,880` bytes) hard API payload cap**. Always verify serialized UTF-8 byte length before calling the RPC, and drop verbose compiled SQL or split massive multi-hundred-table batch facets into per-model `RunEvent`s when approaching `4 MB`:

```python
import json
import uuid
from datetime import datetime, timezone

from google.cloud import datacatalog_lineage_v1 as lineage_v1
from google.protobuf import struct_pb2

OPENLINEAGE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB hard API cap


def build_openlineage_event(project_id: str, dataset: str) -> dict:
    """Build a compact OpenLineage v1 COMPLETE RunEvent under the 5 MB cap."""
    return {
        "eventType": "COMPLETE",
        "eventTime": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "producer": "https://github.com/ersantosnet/gcp-ai-engineering/kc-ai-workshop",
        "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent",
        "run": {"runId": str(uuid.uuid4())},
        "job": {"namespace": f"kc-ai://{project_id}", "name": "build_retail_fct_orders"},
        "inputs": [
            {"namespace": "bigquery", "name": f"{project_id}.{dataset}.thelook_orders_copy"},
            {"namespace": "bigquery", "name": f"{project_id}.{dataset}.thelook_products_copy"},
        ],
        "outputs": [
            {
                "namespace": "bigquery",
                "name": f"{project_id}.{dataset}.retail_fct_orders_certified",
            }
        ],
    }


event = build_openlineage_event("your-gcp-project-id", "kc_ai_workshop")
encoded_bytes = len(json.dumps(event, separators=(",", ":")).encode("utf-8"))
if encoded_bytes >= OPENLINEAGE_MAX_BYTES:
    raise ValueError(f"OpenLineage payload ({encoded_bytes} B) exceeds 5 MB API cap.")

ol_struct = struct_pb2.Struct()
ol_struct.update(event)
# client.process_open_lineage_run_event(
#     parent=f"projects/{project_id}/locations/us",
#     open_lineage=ol_struct,
# )
```

### Mandatory Retention & CMEK Constraints

> [!WARNING]
> **Data Lineage `30-Day` Retention & No CMEK:** The Data Lineage API retains lineage events and derived links for **`30` days** and does **not** currently support **CMEK** (Customer-Managed Encryption Keys). Two architectural consequences follow immediately: (1) monthly or quarterly regulatory jobs that have not executed in 31 days vanish from live lineage queries unless re-run or re-emitted; (2) enterprises subject to multi-year audit retention (SOX, BCBS 239, HIPAA) or strict CMEK mandates must schedule periodic lineage snapshot exports into a CMEK-encrypted BigQuery archive table (and avoid placing sensitive payload values inside custom OpenLineage job facets).

## Operational Quotas & FinOps Cost Formulas

Observability scans can easily rival query workloads in spend if left unthrottled on every raw table every hour. Model two distinct cost drivers using the illustrative snapshot in [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json).

### `DATA_DOCUMENTATION` Token Cost (`thoughtsTokenCount` Billed as Output!)

Cloud Logging records `billableTokenUsage` for every `DATA_DOCUMENTATION` scan. A frequent FinOps surprise is ignoring reasoning tokens: **`thoughtsTokenCount` is billed at the *output* token rate**, which is roughly **8x higher** than the input token rate on `gemini-3.8-flash` (\$2.50 vs. \$0.30 per 1M tokens) and `gemini-4-argon` (\$10.00 vs. \$1.25 per 1M tokens)!

$$
\text{Cost}_{\text{doc}} = \frac{T_{\text{prompt}}}{10^6} \cdot r_{\text{in}} + \frac{T_{\text{candidates}} + T_{\text{thoughts}}}{10^6} \cdot r_{\text{out}}
$$

### DataScan Compute Cost (Dataplex DCU-Hours + BigQuery Scan)

For `M` monthly profiling or Auto DQ scan runs averaging \(h_{\text{dcu}}\) DCU-hours per run (illustrative rate \$0.089 / DCU-hour from `pricing.json`) plus BigQuery scan volume \(b_{\text{scan}}\) (after applying `sampling_percent` \(s \in (0, 1]\) and partition `row_filter` selectivity \(p \in (0, 1]\)):

$$
\text{Cost}_{\text{scan,USD}} = M \cdot \left( h_{\text{dcu}} \cdot 0.089 + \frac{\max(b_{\text{full}} \cdot p \cdot s, 10\text{ MiB})}{2^{40}} \cdot 6.25 \right)
$$

Verify both formulas on a 500-table domain estate with Python:

```python
# 1. DATA_DOCUMENTATION scan across 500 tables (including thinking tokens!)
tables = 500
prompt_tok, cand_tok, thought_tok = 4_500, 1_200, 3_800  # per table
r_in, r_out = 0.30, 2.50  # gemini-3.8-flash illustrative USD / 1M tokens
cost_ignoring_thoughts = tables * (prompt_tok / 1e6 * r_in + cand_tok / 1e6 * r_out)
cost_actual = tables * (prompt_tok / 1e6 * r_in + (cand_tok + thought_tok) / 1e6 * r_out)
print(f"Naive estimate: ${cost_ignoring_thoughts:.2f} | Actual (with thoughts): ${cost_actual:.2f}")
# Naive estimate: $2.17 | Actual (with thoughts): $6.93  (>3x higher!)

# 2. Profiling scan: full 2 TiB table daily vs. 7-day partition filter (p=0.05) + 20% sample (s=0.20)
b_full_tib = 2.0
daily_runs = 30
bq_full = daily_runs * b_full_tib * 6.25
bq_pruned = daily_runs * (b_full_tib * 0.05 * 0.20) * 6.25
print(f"Unfiltered monthly BQ: ${bq_full:.2f} | Partition+sampled: ${bq_pruned:.2f}")
# Unfiltered monthly BQ: $375.00 | Partition+sampled: $3.75  (99% reduction!)
```

Leaving `thoughtsTokenCount` out of FinOps forecasts underestimates `DATA_DOCUMENTATION` token bills by **more than 3x**, and pairing a partition `row_filter` with `sampling_percent=20.0` cuts profiling scan spend by **99%** on partitioned fact tables.

### Module 03 Operational Quotas & Limits Reference

| Service / Feature | Verified Limit / Behavior | Operational Action |
| :--- | :---: | :--- |
| Auto Data Quality rules | **`<= 1,000`** rules / `DataScan`, `7` dimensions | Split mega-tables or reuse rule templates across domains. |
| Enrichment Task targets | **`<= 500`** target resources / task | Scope one Enrichment Task per business subdomain. |
| Enrichment Task runtime | **`20–60` minutes** | Trigger off-peak via scheduled orchestration. |
| Enrichment Task proposals | **`<= 250`** proposals / batch | Pair with `>= 85%` confidence and `<= 5pp` accuracy gate. |
| `SearchLineageStreaming` depth | **`<= 100`** hops (multi-region) | Prefer over client-side `search_links` loops. |
| Data Lineage retention | **`30` days** | Export snapshots to BigQuery for multi-year compliance audits. |
| Data Lineage CMEK | **Not supported** | Never embed sensitive customer values inside OpenLineage facets. |
| OpenLineage v1 payload | **`5 MB`** hard cap (`5,242,880` B) | Measure UTF-8 JSON bytes pre-flight; strip huge SQL blobs. |

## Break-It Scenarios & Incident Postmortems

### Incident 01: Actuarial Chatbot Under-Reported Incurred Loss Ratio by 11%

**Symptom:** Following a silent upstream claims feed outage, an insurance executive asked for the current Incurred Loss Ratio by line of business. The agent queried `kc_ai_workshop.ins_claims_txn` and reported an unusually healthy ratio — missing `20` `NULL` claims (`8.33%`) and omitting `45` days of recent hurricane losses.

**Root Cause:** Auto DQ rules existed in Git (`data/dq_rules/ins_claims_txn.yaml`) and ran nightly, **yet `catalogPublishingEnabled` was set to `false`**. Failures sent emails to an unmonitored distribution list, while the catalog entry showed no scorecard and the agent defaulted missing DQ status to `dq_passed = True` (fail-open!).

**Remediation:**

1. Set `catalogPublishingEnabled: true` on every certified table's `DataQualitySpec`.
2. Switch the Layer 1 metadata gate to **fail-closed**: treat missing, expired, or failed `data-quality-scorecard` aspects identically as `dq_passed = False`, blocking queries at `0 B` billed.
3. Surface exact failed dimensions (`COMPLETENESS`, `FRESHNESS`) and steward contact info in the refusal message.

### Incident 02: Inverted `sqlAssertion` Passed Every Night While Data Was Stale

**Symptom:** An engineer wrote a freshness rule `sqlStatement: "SELECT 1 FROM (SELECT MAX(loss_date) AS max_dt FROM ${data()}) WHERE max_dt >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)"`. The scan reported **FAILED** when data was healthy and **PASSED** during a 45-day outage!

**Root Cause:** Confusing *expectation* semantics with *violation-query* semantics. In Dataplex Auto DQ, `sqlAssertion` returns **failing/violating rows** — returning `0` rows means **PASS**, and returning `>= 1` rows means **FAIL**.

**Remediation:**

1. Flip the inequality to select violations (`WHERE max_dt < DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)`).
2. Add synthetic negative unit tests in CI executing every `sqlAssertion` against both a passing fixture (`retail_fct_orders_certified`) and a deliberately corrupted fixture (`ins_claims_txn`).

### Incident 03: `ImportError` Trying to Import `UnstructuredDataProfileSpec`

**Symptom:** A teammate copied a preview REST docs example into Python and wrote `from google.cloud.dataplex_v1 import UnstructuredDataProfileSpec`, crashing production deployment under `google-cloud-dataplex==2.22.0`.

**Root Cause:** Generated Python gapic client libraries frequently lag Preview REST v1 endpoints. In `google-cloud-dataplex==2.22.0`, `DataProfileSpec.Mode.LIGHTWEIGHT` and `DataScan.execution_identity` exist natively, whereas `UnstructuredDataProfileSpec` does not.

**Remediation:**

1. Route `UNSTRUCTURED` ObjectTable profiling through `build_unstructured_profile_rest_request()` + `invoke_dataplex_rest_v1()` using `AuthorizedSession` with caller ADC credentials.
2. Add an explicit SDK capability matrix test so upgrades past `2.22.0` flag when the native proto arrives and the REST fallback can be retired cleanly.

### Incident 04: OpenLineage Batch Rejected (`400`) & Missing Quarterly Lineage

**Symptom:** A `dbt Core` post-run hook uploading a single combined OpenLineage v1 event containing full compiled SQL for 180 models failed with `400 Payload Exceeds 5 MB`. Two months later, internal auditors investigating a quarterly close table saw an empty lineage graph.

**Root Cause:** Bundling 180 models with full compiled SQL strings pushed the single JSON document to `7.4 MB`, breaching the **`5 MB` hard cap**. Separately, the quarterly close table had last executed `62` days earlier, past Data Lineage's **`30-day` retention** window.

**Remediation:**

1. Emit one OpenLineage `RunEvent` per model (or shard batch outputs under `4 MB`) with a pre-flight `len(json_bytes) < 5 * 1024 * 1024` assertion, omitting raw compiled SQL bodies when unnecessary.
2. Schedule a weekly lineage exporter job reading `search_lineage_streaming` and appending deduplicated `(snapshot_date, source_fqn, target_fqn, dependency_type)` rows into a CMEK-encrypted BigQuery audit table with 7-year retention.

## Architectural Design Trade-Offs

### Profiling Cadence Strategy by Tier

Running `STANDARD` profiling at `100%` sampling on every table wastes budget without improving agent accuracy. Apply a tiered observability policy:

| Asset Tier | Profiling Mode & Sampling | Auto DQ Policy | `DATA_DOCUMENTATION` |
| :--- | :--- | :--- | :--- |
| **`GOLD` (Certified AI)** | `STANDARD`, `100%` (or partition filter + `25%` if `> 100 GiB`) | All `7` dimensions, `catalogPublishingEnabled: true`, **fail-closed `0 B` gate** | Grounded Enrichment Task + human review |
| **`SILVER` (Curated)** | `Mode.LIGHTWEIGHT`, daily/weekly | Key `COMPLETENESS` + `FRESHNESS` + `UNIQUENESS` rules | Draft-only (`catalog_publishing_enabled=False`) |
| **`BRONZE_ADHOC` (Staging)** | Skip or on-demand `LIGHTWEIGHT` (`5%` sample) | Blocked from AI agents by Layer 1 tier gate anyway | Skip (do not spend tokens documenting traps!) |
| **Unstructured SOPs (GCS)** | REST v1 `UNSTRUCTURED` (`graph-profile`) on file updates | Bucket manifest & staleness checks | Feeds Tier 2+ Enrichment Tasks as grounding input |

### `EXACT_COPY` Only vs. `EXACT_COPY + OTHER` in Automated PII Alerts

Alerting on `EXACT_COPY` alone produces near-zero false positives and safely drives automated **quarantine** (immediately setting `block_agent_queries=true` on `stg_pii_leak_demo`). However, a malicious or sloppy transform such as `LOWER(TRIM(email_address))` or `TO_BASE64(CAST(email_address AS BYTES))` registers as `OTHER` while still exposing PII. The right production architecture uses **two-speed governance**:

1. **Automated Hard Quarantine (`EXACT_COPY`):** Immediately block downstream unmasked tables/views from AI access and notify the data steward.
2. **Scheduled DLP Inspection + Review Queue (`OTHER`):** Pair `OTHER` edges descending from `RESTRICTED_PII` tables with a sampled Cloud DLP v2 inspection job (\$1.00/GB illustrative rate) to confirm whether PII infoTypes (`EMAIL_ADDRESS`, `US_SOCIAL_SECURITY_NUMBER`) survived transformation.

## Self-Check Review Questions

1. **SDK Gap Handling:** You need to profile a BigLake ObjectTable (`kc_ai_workshop.obj_governance_sops`) containing PDF governance SOPs while pinned to `google-cloud-dataplex==2.22.0`. Which two features *are* available natively in `2.22.0`, which one requires REST v1, and what aspect does unstructured profiling publish?
2. **`sqlAssertion` Semantics:** Why does `claims-partition-freshness` in `data/dq_rules/ins_claims_txn.yaml` select `WHERE max_dt < DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)` instead of `>=`, and why does it reference `${data()}` instead of `kc_ai_workshop.ins_claims_txn`?
3. **Auto DQ Gate Math:** In `kc_ai_workshop.ins_claims_txn`, `240` rows have `NULL` `paid_loss_usd` whenever `MOD(id, 12) = 0`. What completeness ratio does Auto DQ compute, and how many bytes does BigQuery bill when an agent queries it through `check_metadata_gate()`?
4. **Enrichment Promotion:** An Enrichment Task proposes a column description for `int_accr_bp` with confidence `0.91` and a valid citation to `fintech_delinquency_dictionary.md`, yet golden-set evaluation accuracy drops from `0.90` to `0.83`. Should the task auto-publish?
5. **Lineage FinOps & Audit:** A fintech CISO mandates (a) CMEK encryption for every lineage record and (b) 5-year lineage retention for SOX audits. Can `datalineage.googleapis.com` alone satisfy those two requirements?
6. **Hidden Token Multiplier:** Why did a `DATA_DOCUMENTATION` batch cost `3.2x` more than an engineer's spreadsheet estimate based solely on `promptTokenCount` and `candidatesTokenCount`?

### Concise Answer Key

1. `DataProfileSpec.Mode.LIGHTWEIGHT` and `DataScan.execution_identity` are native in `2.22.0`; `UnstructuredDataProfileSpec` is absent and uses the REST v1 fallback (`mode: "UNSTRUCTURED"` via `build_unstructured_profile_rest_request`), publishing a **`graph-profile`** aspect.
2. `sqlAssertion` uses **violation-query semantics** (`0` rows = PASS, `>= 1` rows = FAIL), so the `WHERE` clause must match *stale* data (`<`). `${data()}` binds dynamically to the scanned table plus active `row_filter`/`sampling_percent`, keeping rules portable across environments.
3. `20` of `240` rows are `NULL`, giving completeness `220 / 240 = 0.9167` (`91.67% < 99%` threshold -> **FAIL**). `check_metadata_gate()` blocks pre-execution at **`0 B`** billed.
4. **No (`BLOCK_ROLLOUT`).** Accuracy fell by **`7.0pp` (`0.07`)**, exceeding the **`<= 5pp` (`0.05`)** maximum regression guard even though confidence (`0.91 >= 0.85`) and citation checks passed.
5. **No.** Data Lineage retains history for **`30` days** and does **not** currently support **CMEK**. Export periodic lineage snapshots into a CMEK-encrypted BigQuery archive table (and keep sensitive literals out of OpenLineage payloads).
6. `DATA_DOCUMENTATION`'s `billableTokenUsage` bills **`thoughtsTokenCount` at the output token rate** (which is ~8x the input rate on `gemini-3.8-flash` and `gemini-4-argon`). Omitting thinking tokens drastically underestimates cost.

## Companion Labs, Primers & Official Documentation

### Workshop Companions

- [Module 03 Overview](../03_data_quality_profiling_insights_and_lineage/README.md) · Lessons [`03.1`](../03_data_quality_profiling_insights_and_lineage/03.1_data_profiling_standard_lightweight_and_unstructured/README.md), [`03.2`](../03_data_quality_profiling_insights_and_lineage/03.2_auto_data_quality_rules_as_code_and_trust_gate/README.md), [`03.3`](../03_data_quality_profiling_insights_and_lineage/03.3_data_documentation_insights_and_enrichment_tasks/README.md), [`03.4`](../03_data_quality_profiling_insights_and_lineage/03.4_data_lineage_streaming_openlineage_and_pii_trace/README.md)
- Rule specs & helpers: [`data/dq_rules/retail_fct_orders_certified.yaml`](../data/dq_rules/retail_fct_orders_certified.yaml) · [`data/dq_rules/ins_claims_txn.yaml`](../data/dq_rules/ins_claims_txn.yaml) · [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py) · [`kc_ai_lab/safety.py`](../kc_ai_lab/safety.py) · [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json)
- Architecture & quick reference: [ADR-03](../architectures/03_adr_dq_profiling_and_lineage.md) · [Cheatsheet 03](../cheatsheets/03_auto_dq_profiling_and_lineage.md) · Previous: [Lecture 02](02_glossaries_relationships_and_context_sets.md) · Next: [Lecture 04 — Data Domains, Data Products, `metadataFeeds` & Sovereignty](04_domains_products_and_event_governance.md)

### Foundational Repository Primers

- [03 · Missingness and Data Quality](../../../learning/01-exploratory-data-analysis/03_missingness_and_data_quality.ipynb) — null mechanisms, completeness metrics, and bias in SQL aggregations
- [02 · Distributions, Outliers and Transformations](../../../learning/01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb) — interpreting quantiles, skew, and range expectations
- [04 · Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) — confidence thresholds and regression tolerance bands
- [01 · Threat Model for LLM Apps](../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) — context poisoning and PII data-exfiltration paths

### Official Google Cloud Documentation

| Topic | Documentation |
| :--- | :--- |
| Data Profiling | [Data profiling overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview) · [Use data profiling](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-profiling) · [REST `UnstructuredDataProfileSpec`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/UnstructuredDataProfileSpec) |
| Auto Data Quality | [Auto data quality overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) · [Rules as code](https://docs.cloud.google.com/knowledge-catalog/docs/manage-data-quality-rules-as-code) · [System rule templates](https://docs.cloud.google.com/knowledge-catalog/docs/system-rule-templates-list) · [Policy-as-code DQ workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow) |
| Insights & Token Usage | [Data insights for structured data](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data) · [Monitor insights token usage](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage) |
| Enrichment Tasks | [About enrichment tasks](https://docs.cloud.google.com/knowledge-catalog/docs/about-enrichment-tasks) · [Create enrichment tasks](https://docs.cloud.google.com/knowledge-catalog/docs/create-enrichment-tasks) · [Configure enrichment connectors](https://docs.cloud.google.com/knowledge-catalog/docs/configure-enrichment-connectors) |
| Data Lineage & Streaming | [About data lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) · [Search lineage streaming API](https://docs.cloud.google.com/knowledge-catalog/docs/search-lineage-streaming-api) · [PII leakage tracing](https://docs.cloud.google.com/knowledge-catalog/docs/lineage-use-cases-pii-leakage) · [Multi-region lineage](https://docs.cloud.google.com/knowledge-catalog/docs/multi-region-lineage-overview) |
| OpenLineage v1 | [OpenLineage integration](https://docs.cloud.google.com/knowledge-catalog/docs/open-lineage) · [OpenLineage mapping](https://docs.cloud.google.com/knowledge-catalog/docs/openlineage-mapping) · [REST `processOpenLineageRunEvent`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/rest/v1/projects.locations/processOpenLineageRunEvent) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
