# Lesson 04.2 — Serverless Profiling, Unstructured `GraphProfile`, Auto Data Quality, Enrichment Agents & Org Constraints

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 04 — Knowledge Catalog Governance, Quality, Lineage & SDP](../README.md)
**Companions:** [Lecture 04](../../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) · [ADR 04](../../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Registering a table in a catalog tells you it *exists*; it does not tell you whether `total_usd` quietly turned negative at 3:00 AM, whether a bucket of 12,000 scanned supplier PDFs hides extractable contract entities, or whether a junior script created an unmonitored `DataScan` that never publishes results.

Think of this lesson as moving from an inventory list to an automated factory quality-assurance floor:

1. **Structured Data Profiling (`DataProfileSpec`):** Inspects a statistical sample of every table (`STANDARD` or `LIGHTWEIGHT`) to quantify null rates, distinct cardinality, distributions, and quantiles—producing the empirical baseline needed to write sharp rules.
2. **Unstructured Data Profiling (`UnstructuredDataProfileSpec` -> `GraphProfile`):** Applies Gemini over BigQuery object tables via the **Dataplex REST API** (not yet exposed in Python GAPIC) to infer entity-relationship graphs (`NodeType` + `EdgeType`) from PDFs, invoices, and text blobs—paced carefully beneath the **`140` scans/day** operational cap.
3. **Auto Data Quality (`DataQualitySpec`) Policy-as-Code:** Stores declarative expectations in Git, validates rules in pull requests, exports pass/fail telemetry to BigQuery, and gates Gold publication.
4. **Human-in-the-Loop Enrichment Agents (`build-agent-to-enrich-metadata`):** Uses an ADK agent powered by **`gemini-3.8-flash`** (routed to `"global"`) to draft catalog descriptions into local Markdown so engineers review `git diff --no-index` before calling `UpdateEntry`.
5. **Custom Organization Policy Constraints & Hive-Partitioned Export:** Enforces CEL policies on `dataplex` and `datalineage.googleapis.com/Process` mutations (`<= 20` per resource type) and snapshots catalog metadata into BigQuery-queryable Hive-partitioned `.jsonl` archives (`1,000,000` entries/file).

> **Math Intuition & Go Deeper:** Connect sampling uncertainty and data-contract thresholds in this lesson to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), [Missingness and Data Quality](../../../../learning/01-exploratory-data-analysis/03_missingness_and_data_quality.ipynb), and [From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Configure `DataProfileSpec` scans in `STANDARD` vs. `LIGHTWEIGHT` mode with custom execution identities and quantify binomial sampling error for `sampling_percent`.
2. Build and pace REST-only `UnstructuredDataProfileSpec` (`GraphProfile`) requests over BigQuery object tables using `AuthorizedSession` (`x-goog-user-project`) within the `140` scans/day quota cap.
3. Author versioned Policy-as-Code Auto Data Quality (`DataQualitySpec`) suites exported to BigQuery and verified by SQL assertions.
4. Execute the four-stage `build-agent-to-enrich-metadata` loop (`download` -> `enrich` via `gemini-3.8-flash` on `global` -> `git diff` -> `publish`).
5. Author CEL custom organization policy constraints for `dataplex` resources and `datalineage.googleapis.com/Process`, and export catalog snapshots to Hive-partitioned GCS `.jsonl` files inside a VPC Service Controls perimeter.

## Architecture & Control Flow

```mermaid
flowchart TB
    subgraph Assets["us-central1 Governed Assets"]
        TAB["BigQuery & Managed Iceberg<br/>Tables (Bronze / Silver / Gold)"]
        OBJ["BigLake Object Tables<br/>(Unstructured GCS PDFs & Blobs)"]
    end

    subgraph Scans["Serverless Profiling & Quality Plane"]
        PROF["DataProfileSpec<br/>(STANDARD / LIGHTWEIGHT)"]
        UNST["REST UnstructuredDataProfileSpec<br/>(140/day cap -> GraphProfile)"]
        DQ["Auto Data Quality (DataScan)<br/>(Policy-as-Code + BQ Export)"]
    end

    subgraph GovOps["Enrichment, Guardrails & Archive"]
        AGT["ADK Enrichment Agent<br/>(gemini-3.8-flash, global)<br/>download -> enrich -> git diff -> publish"]
        CEL["Custom Org Constraints (CEL)<br/>(dataplex + lineage Process, max 20)"]
        EXP["metadataJobs EXPORT<br/>(Hive JSONL, 1M entries/file)"]
    end

    TAB --> PROF --> DQ
    OBJ --> UNST
    TAB --> AGT
    CEL -. "CREATE / UPDATE" .-> Scans
    DQ --> EXP
    UNST --> EXP
    AGT --> EXP
```

## Deep-Dive Technical Mechanics

### 1. Serverless Data Profiling (`STANDARD` vs. `LIGHTWEIGHT`) & Sampling Math

`dataplex_v1.DataProfileSpec` runs serverless SQL profiling inside BigQuery and publishes summaries to the system `data-profile` aspect when `catalog_publishing_enabled=True`. Choose **`LIGHTWEIGHT`** (`PREVIEW` scope) for rapid low-cost discovery across sprawling Bronze landing tables, and **`STANDARD`** for full statistical distributions (quartiles, mean, standard deviation, top-$N$ values, string length bounds) on curated Silver and Gold tables. Configure a **custom execution identity** so compute bills cleanly under the owning project while enforcing BigQuery row-level and column-level security policies during the scan.

When setting `sampling_percent < 100`, an estimated binary column defect rate $\hat{p}$ (such as null fraction) over $n$ sampled rows carries binomial standard error:

$$\text{SE}(\hat{p}) = \sqrt{\frac{\hat{p}(1 - \hat{p})}{n}}$$

```python
import numpy as np

# Compare sampling error at 1,000 vs 25,000 sampled rows for a 3% null rate
p_hat = 0.03
se_small, se_large = np.sqrt(p_hat * (1.0 - p_hat) / np.array([1_000, 25_000]))
# se_small ~= 0.00539 (0.54 pp), se_large ~= 0.00108 (0.11 pp)
```

For rare anomalies ($p < 0.001$), pair lightweight sampling on Bronze with `100%` partition-filtered (`row_filter`) Auto Data Quality scans on Silver and Gold.

### 2. REST-Only Unstructured Data Profiling (`UnstructuredDataProfileSpec` -> `GraphProfile`)

In `google-cloud-dataplex` `2.22.0`, `UnstructuredDataProfileSpec` is **not present in GAPIC Python types**—it is invoked via the **Dataplex REST API** (`POST https://dataplex.googleapis.com/v1/projects/{project}/locations/{location}/dataScans?dataScanId={id}`, Public Preview) with `type: "UNSTRUCTURED_DATA_PROFILE"` over a BigQuery object table, or triggered during Cloud Storage discovery scans with `semanticInferenceEnabled: true`.

| Field | Default / Value | Purpose |
| :--- | :--- | :--- |
| `graphProfilePublishingEnabled` | `false` | Set `true` to publish the inferred `dataplex-types.global.graph-profile` (`GraphProfile`) aspect onto the object table catalog entry |
| `customizedPrompt` | Optional string | Domain-specific extraction guidance (for example, extract supplier entities, renewal clauses, and SLA penalties) |
| `globalEndpointEnabled` | `true` / `false` | Routes Gemini entity/relationship extraction through the global endpoint for higher throughput when regional pinning is not mandated |
| **Output Graph Schema** | `NodeType` + `EdgeType` | Infers entities with `primaryKeys` and directed relationships with `ForeignKey` mappings for rapid SQL/pipeline extraction into structured tables |
| **Operational Cap** | **`140` scans/day** | Pace multi-bucket backfills with $D_{\text{days}} = \lceil N_{\text{scans}} / 140 \rceil$ across scheduled batches |

```python
import math

total_object_tables, unstructured_daily_cap = 320, 140
schedule_days = math.ceil(total_object_tables / unstructured_daily_cap)  # 3 days
```

### 3. Auto Data Quality (`DataQualitySpec`) Policy-as-Code

Define `DataQualitySpec` rules declaratively in Git and deploy via Terraform or CI/CD rather than editing console rules manually:

- **Built-in rule types:** `nonNullExpectation`, `rangeExpectation`, `setExpectation`, `regexExpectation`, `uniquenessExpectation`, `statisticRangeExpectation`, `rowConditionExpectation`, `tableConditionExpectation`, and custom `sqlAssertion`.
- **Dimensions:** `COMPLETENESS`, `VALIDITY`, `UNIQUENESS`, `INTEGRITY`, `CONSISTENCY`, and `ACCURACY`.
- **Rule bootstrapping:** Call `DataScanServiceClient.generate_data_quality_rules()` against a completed `DataProfileSpec` scan to draft baseline YAML rules, then tighten thresholds in code review.
- **Audit & alerting:** Enable `catalog_publishing_enabled=True`, export every run's rule outcomes via `post_scan_actions.bigquery_export`, and trigger downstream CI/CD blocks or alerts when pass rate $N_{\text{valid}} / N_{\text{total}} < \tau$.

### 4. Metadata Enrichment Agent (`build-agent-to-enrich-metadata`)

Modeled on the official `GoogleCloudPlatform/knowledge-catalog` (`samples/enrichment`) ADK blueprint, this four-step workflow keeps AI drafting auditable and reversible using canonical **`gemini-3.8-flash`** (`resolve_model_location("gemini-3.8-flash") == "global"`):

1. **`enrichment.download`:** Snapshots current BigQuery and Lakehouse entry schemas and descriptions into local Markdown files.
2. **`enrichment.enrich`:** Runs an ADK agent consulting local docs or external knowledge bases via MCP to generate proposed table/column explanations and business context.
3. **`git diff --no-index`:** Surfaces exact proposed text diffs for domain-steward pull-request review—blocking hallucinated definitions before catalog mutation.
4. **`src.enrichment.publish`:** Applies approved `overview` aspects to Knowledge Catalog using `UpdateEntry` (never raw unreviewed auto-publishing on Gold data products).

### 5. Custom Organization Policy Constraints (`dataplex` & `lineage`)

Enforce preventative governance guardrails at the organization, folder, or project level on `CREATE` and `UPDATE` using Common Expression Language (CEL), up to **`20` custom constraints per resource type**:

| Family | Supported Resource Types | Key Inspectable CEL Fields | Limitations |
| :--- | :--- | :--- | :--- |
| **`dataplex-custom-constraints`** | `AspectType`, `EntryType`, `EntryGroup`, `DataScan`, `MetadataJob` | Scan publishing flags, BigQuery export config, naming prefixes, labels | `CREATE` / `UPDATE` only; existing resources audited via dry-run policy |
| **`lineage-custom-constraints`** | `datalineage.googleapis.com/Process` | `resource.name`, `displayName`, `origin.name`, `origin.sourceType` | Checked by `CreateProcess`, `UpdateProcess`, `ProcessOpenLineageRunEvent`; **`Run` and `LineageEvent` are unsupported** |

```yaml
# Example custom constraint requiring every DataScan to publish catalog results
name: organizations/ORGANIZATION_ID/customConstraints/custom.requireDataScanCatalogPublishing
resourceTypes:
  - dataplex.googleapis.com/DataScan
methodTypes:
  - CREATE
  - UPDATE
condition: "resource.dataQualitySpec.catalogPublishingEnabled == true || resource.dataProfileSpec.catalogPublishingEnabled == true"
actionType: ALLOW
displayName: Require Knowledge Catalog publishing on DataScans
description: Ensures quality and profile results remain visible on catalog entries.
```

### 6. Hive-Partitioned Metadata Export (`export-metadata`)

Submit `projects.locations.metadataJobs` with `type: "EXPORT"` (organization-, project-, or entry-group-scoped, optionally filtered by `entryTypes` and `aspectTypes`) to write BigQuery-compatible Hive-partitioned `.jsonl` files to Cloud Storage:

```text
gs://<bucket>/metadata-exports/year=2026/month=11/day=26/.../1.jsonl
```

- **File cap:** Up to **`1,000,000` entries per `.jsonl` file**.
- **VPC-SC requirement:** The target Cloud Storage bucket must reside inside the **same VPC Service Controls perimeter** as the exported catalog scope.

## Hands-On Execution Guide

Run these commands from the repository root:

```bash
# 1. Offline plan + GAPIC/REST payload validation + static SQL guardrails ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.2_profiling_unstructured_graphprofile_dq_agents_and_constraints/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run (us-central1)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.2_profiling_unstructured_graphprofile_dq_agents_and_constraints/demo.py --sql-dry-run

# 3. Guarded LIVE-CORE execution
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.2_profiling_unstructured_graphprofile_dq_agents_and_constraints/demo.py

# 4. Inspect reference solution plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.2_profiling_unstructured_graphprofile_dq_agents_and_constraints/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook verifying `DataProfileSpec`, sampling variance curves, REST-only `UnstructuredDataProfileSpec` (`140`/day), `DataQualitySpec`, `gemini-3.8-flash` enrichment workflow, CEL constraints, and Hive `.jsonl` export. |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI constructing GAPIC `DataProfileSpec`/`DataQualitySpec`, REST `UnstructuredDataProfileSpec`, CEL org constraints, and running live BigQuery DQ assertion SQL. |
| [`exercise.py`](./exercise.py) | Hands-on stub (`--print-plan` prints TODOs; default raises `NotImplementedError`) to implement `plan_unstructured_profile_batches()` and `validate_custom_constraint_spec()`. |
| [`solution.py`](./solution.py) | Complete reference solution enforcing the `140`/day unstructured cap and `<= 20` custom constraint limit plus `Process`-only lineage guard. |
| [`demo.sql`](./demo.sql) | GoogleSQL creating a Hive-partitioned external table over `export-metadata` `.jsonl` outputs, DQ audit log table, and Auto-DQ equivalent assertion queries over `lakehouse_bronze.orders_raw`. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` tasks to build multi-dimension DQ scorecards over `lakehouse_bronze.orders_raw`. |
| [`solution.sql`](./solution.sql) | Reference SQL computing `COMPLETENESS`, `VALIDITY`, and `UNIQUENESS` pass rates and gate verdicts on `lakehouse_bronze.orders_raw`. |

## Production Verification Checklist

- [ ] `UnstructuredDataProfileSpec` calls route through `AuthorizedSession` REST with `x-goog-user-project` and stay at or below `140` scans/day.
- [ ] Auto-DQ `DataScan` rules live in Git, publish to catalog (`catalog_publishing_enabled=True`), and export run history to BigQuery.
- [ ] Enrichment agent specifies canonical `gemini-3.8-flash` on `"global"` and enforces PR diff review before `UpdateEntry`.
- [ ] Custom lineage constraints target `datalineage.googleapis.com/Process` only, and total custom constraints remain `<= 20` per resource type.
- [ ] `export-metadata` target GCS buckets sit inside the same VPC Service Controls perimeter and stay within `1,000,000` entries per `.jsonl` shard.

## Official Documentation Links

- [Data Profiling Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview)
- [Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview)
- [Policy-as-Code Data Quality Workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow)
- [Knowledge Catalog Data Insights for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
