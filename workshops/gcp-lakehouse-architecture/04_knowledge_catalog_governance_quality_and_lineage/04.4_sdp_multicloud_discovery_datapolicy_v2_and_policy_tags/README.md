# Lesson 04.4 — SDP Multi-Cloud Discovery, `DataPolicy` v2, Policy Tag Replication, Compute Delegation & Break-It #8

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Break-It Lab:** `#8`
**Module:** [Module 04 — Knowledge Catalog Governance, Quality, Lineage & SDP](../README.md)
**Companions:** [Lecture 04](../../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) · [ADR 04](../../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Suppose you install biometric locks on the front doors of your `us-central1` headquarters, verify every employee's badge level (executives see raw SSNs, support reps see masked emails, contractors see `NULL`), and route deliveries through a single checked gate. Then you open a disaster-recovery branch office in `us-east4` and run a script to copy the **exact door lock models and serial numbers** (`taxonomies:import`)—without copying the **employee badge roster** (IAM bindings) or even screwing the locks onto every door (column-tag attachments).

The morning you fail over to `us-east4`, two bad things happen simultaneously (**Break-It `#8`**): authorized analysts get locked out of protected columns (`Access Denied` because `roles/datacatalog.categoryFineGrainedReader` and `roles/bigquerydatapolicy.maskedReader` never synced), while newly added replica columns sit completely unmasked.

This lesson builds a complete, zero-duplication data privacy defense spanning four layers:

1. **Multi-Cloud & AI Continuous Discovery:** **Sensitive Data Protection (SDP / Cloud DLP)** profiles BigQuery/BigLake, Cloud Storage, Vertex AI datasets & tuning jobs, and Amazon S3 buckets (heuristic sampling up to `30 GB` per bucket with Security Command Center Enterprise).
2. **In-Place Masking & Deterministic Crypto:** **`DataPolicy` v2** dynamic data masking, `DLP_DETERMINISTIC_ENCRYPT` (Cloud KMS-wrapped AES-SIV), and **compute delegation** so Managed Service for Apache Spark honors the exact same BigQuery column policies without duplicating tables.
3. **Break-It `#8` Cross-Region Policy Tag Reconciliation:** Automating `taxonomies:import` paired with continuous IAM and column-attachment parity verification across regions (`us-central1` -> `us-east4`).
4. **AI Safety Gate Preview (DLP Strictly Before Regional Model Armor):** Screening analytical payloads with `lakehouse_lab.safety.screen_text_dlp_then_model_armor()` against `modelarmor.us-central1.rep.googleapis.com` using workshop-scoped templates only—**never mutating project-wide Model Armor floor settings**.

> **Math Intuition & Go Deeper:** Connect rare-event sampling probability and safety-gate layering to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Probability & Information](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb), and [Scale on GCP: Model Armor & Monitoring](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Configure continuous SDP Discovery profiles across BigQuery/BigLake, Cloud Storage, Vertex AI datasets/tuning jobs, and Amazon S3 (`<= 30 GB`/bucket heuristic sampling) and compute rare-PII detection probability.
2. Design **`DataPolicy` v2** dynamic data masking rules (`SHA256`, `EMAIL_MASK`, `ALWAYS_NULL`, `LAST_FOUR_CHARACTERS`, custom UDFs) bound to Policy Tags or `purpose=DATA_GOVERNANCE` Resource Manager tags.
3. Apply **`DLP_DETERMINISTIC_ENCRYPT`** / `DLP_KEY_CHAIN` for privacy-preserving cross-engine joins and explain **compute delegation** through the Spark-BigQuery Connector over the BigQuery Storage Read API.
4. Reproduce and remediate **Break-It `#8`**: detect and repair missing IAM bindings, `DataPolicy` v2 mappings, and column-tag attachments after `taxonomies:import` cross-location replication.
5. Invoke the **Cloud DLP v2 strictly before Regional Model Armor** pipeline (`lakehouse_lab.safety`) without touching project-wide Model Armor floor settings.

## Privacy & Compute Delegation Architecture

```mermaid
flowchart TB
    subgraph Targets["Multi-Cloud & AI Discovery Scope"]
        BQ["BigQuery Native &<br/>Managed Iceberg (us-central1)"]
        GCS["Cloud Storage Buckets<br/>(us-central1 HNS)"]
        VAI["Vertex AI Datasets &<br/>Tuning Jobs"]
        S3["Amazon S3 Buckets<br/>(SCC Enterprise, <= 30 GB sample)"]
    end

    subgraph SDP["Sensitive Data Protection (Cloud DLP)"]
        DISC["Continuous Discovery Profiler<br/>(infoTypes, Sensitivity & Risk)"]
        OUT["Outputs: Knowledge Catalog Aspect,<br/>SCC Findings, BQ Export & Tags"]
    end

    subgraph Enforce["In-Place Enforcement & DR Sync"]
        PT1["Primary Policy Tags (us-central1)<br/>+ DataPolicy v2 + IAM Bindings"]
        PT2["Replica Policy Tags (us-east4)<br/>taxonomies:import + IAM Parity Fix"]
        DEL["Compute Delegation<br/>(Spark-BQ Connector -> Storage Read API)"]
    end

    subgraph AIGate["LLM / Agent Safety Gate (us-central1)"]
        DLP["1. Cloud DLP v2 De-Identify<br/>(Redacts PII First)"]
        MA["2. Regional Model Armor Template<br/>(No Project Floor Edits)"]
    end

    BQ --> DISC
    GCS --> DISC
    VAI --> DISC
    S3 --> DISC
    DISC --> OUT --> PT1
    PT1 -- "taxonomies:import (IDs only!)" --> PT2
    PT1 --> DEL
    BQ --> DLP --> MA
```

## Deep-Dive Technical Mechanics

### 1. Sensitive Data Protection Multi-Cloud & AI Discovery

| Target Platform | Profile Granularity | Automated Governance Actions | Scope & Sampling Notes |
| :--- | :--- | :--- | :--- |
| **BigQuery & BigLake** | Organization, folder, project, dataset, table, column | Auto-attach sensitivity tags for conditional IAM; publish `sensitive-data-protection-profile` aspect to Knowledge Catalog; export to BigQuery | Supports standard tables, snapshots, and BigLake tables in GCS |
| **Cloud Storage (GCS)** | Bucket-level file store data profile | Flag `SENSITIVE_DATA_CMEK_DISABLED` and public exposure in Security Command Center; auto-tag buckets | Covers structured and unstructured objects |
| **Vertex AI Datasets & Tuning Jobs** | Dataset / tuning job profile | Identify raw PII/PHI before supervised fine-tuning bakes it into model weights | Covers GCS- and BigQuery-backed datasets |
| **Amazon S3** | Bucket-level file store data profile | Unified multi-cloud visibility in Security Command Center | Requires **SCC Enterprise**; heuristically samples **up to `30 GB` per bucket** |

When SDP heuristically samples up to `30 GB` of an S3 bucket of size $S$ GB, the coverage fraction is $f_s = \min(1, 30 / S)$. If fraction $p_{\text{pii}}$ of independent objects contain a rare PII type and the sampler inspects $n$ objects, the probability of detecting at least one sensitive object is:

$$P(\text{detect}) = 1 - (1 - p_{\text{pii}})^n$$

```python
import numpy as np

# 500 GB S3 bucket -> 6% coverage; inspecting n=300 objects with 1% rare-PII prevalence
bucket_gb, p_pii, n_sampled = 500.0, 0.01, 300
coverage = min(1.0, 30.0 / bucket_gb)  # 0.06
p_detect = float(1.0 - (1.0 - p_pii) ** n_sampled)  # ~0.9510 (95.1%)
```

For compliance-critical buckets where $p_{\text{pii}} < 0.001$, supplement continuous heuristic profiling with targeted deep inspection (`> 150` predefined detectors) saving findings to BigQuery.

### 2. `DataPolicy` v2 Dynamic Data Masking & `DLP_DETERMINISTIC_ENCRYPT`

BigQuery enforces column-level access control at query time with zero duplicate copies:

- **Tag Attachment:** Bind regional **Policy Tags** (same region and same organization as the table) or **`purpose=DATA_GOVERNANCE` Resource Manager tags** (`1` per column, up to `1,000` unique tags per table), or attach `DataPolicy` v2 rules directly to columns.
- **Masking Rules (up to `9` per Policy Tag, strict rule hierarchy):** `SHA256`, `ALWAYS_NULL`, `DEFAULT_MASKING_VALUE`, `FIRST_FOUR_CHARACTERS`, `LAST_FOUR_CHARACTERS`, `EMAIL_MASK`, `DATE_YEAR_MASK`, `RANDOM_HASH`, or custom SQL **UDF routines**.
- **Access Roles:** Raw values require **`roles/datacatalog.categoryFineGrainedReader`**. Masked values grant **`roles/bigquerydatapolicy.maskedReader`** (or use **Data Policy API v2's inline `grantees` list**).
- **Deterministic Cryptographic Joins (`DLP_DETERMINISTIC_ENCRYPT`):** When cross-engine analytics must join on customer keys without exposing cleartext, BigQuery provides native Cloud KMS-backed AES-SIV functions interoperable with Cloud DLP (`DLP_DETERMINISTIC_ENCRYPT`, `DLP_DETERMINISTIC_DECRYPT`, `DLP_KEY_CHAIN`):

```sql
-- Reference signature (requires Cloud KMS CryptoKey Encrypter/Decrypter IAM + wrapped DEK)
SELECT
  customer_id,
  DLP_DETERMINISTIC_ENCRYPT(
    DLP_KEY_CHAIN(
      'gcp-kms://projects/PROJECT_ID/locations/us-central1/keyRings/lh-ring/cryptoKeys/dlp-key',
      FROM_BASE64('<WRAPPED_AES_SIV_KEY_BASE64>')
    ),
    synthetic_email,
    ''
  ) AS encrypted_email
FROM `PROJECT_ID.lakehouse_silver.customers`;
```

### 3. Compute Delegation (Consistent Masking Across BigQuery & Spark)

For Apache Iceberg tables in Cloud Storage managed by BigQuery, never grant end users direct `roles/storage.objectViewer` on the underlying bucket (which bypasses column masking). Instead:

1. Decouple GCS bucket permissions behind the BigQuery **Cloud resource connection** (`${PROJECT_ID}.us-central1.lakehouse_conn`).
2. Route **Managed Service for Apache Spark** reads through the **Spark-BigQuery Connector** (`.format("bigquery")`), which reads via the **BigQuery Storage Read API**.
3. BigQuery evaluates Policy Tags, `DataPolicy` v2 masking, and Row-Level Security inside the Storage Read API session before streaming Arrow batches to Spark—guaranteeing identical masked or `NULL` values across SQL and Spark.

### 4. Break-It #8: Cross-Location Policy Tag Replication Gap

Policy Tag taxonomies are **regional** and bound to a **single Google Cloud organization**. Replicating a `us-central1` taxonomy into `us-east4` calls the Data Catalog API (requiring **`roles/datacatalog.categoryAdmin`**):

```text
POST https://datacatalog.googleapis.com/v1/projects/{project}/locations/us-east4/taxonomies:import
```

- **The Hidden Trap:** `taxonomies:import` **preserves taxonomy and policy tag IDs**, **NOT IAM bindings or column attachments**, and future edits in `us-central1` do **not** propagate automatically. Calling `taxonomies:import` overwrites the target taxonomy structure while leaving `roles/datacatalog.categoryFineGrainedReader`, `roles/bigquerydatapolicy.maskedReader`, `DataPolicy` v2 rules, and target-table column bindings empty or drifted.
- **Organization-Migration Caveat:** Moving a project into a different Google Cloud organization breaks console management links to the original taxonomy and prevents attaching those tags to new columns (requiring recreation in the new organization).
- **Permanent Fix:** Schedule idempotent `taxonomies:import` via Cloud Scheduler or Terraform **and** immediately run an automated parity reconciliation that:
  1. Verifies matching policy tag IDs in `us-central1` and `us-east4`.
  2. Re-applies `categoryFineGrainedReader` and `DataPolicy` v2 `grantees` / `maskedReader` bindings in `us-east4`.
  3. Audits every replicated table's column-to-policy-tag attachments before declaring DR failover readiness.

### 5. Preview: Cloud DLP v2 Strictly Before Regional Model Armor

Before any BigQuery query result or user prompt enters Gemini (`gemini-3.8-flash` / `gemini-4-argon`), `lakehouse_lab.safety.screen_text_dlp_then_model_armor()` enforces strict two-stage screening:

1. **Stage 1 — Cloud DLP v2 (`deidentify_content`):** Redacts `EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, and `CREDIT_CARD_NUMBER` first, summing findings via `overview.transformation_summaries[].results[].count`.
2. **Stage 2 — Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`):** Screens **only the DLP-redacted text** against workshop template `lakehouse-workshop-ma-guard` (`sanitize_user_prompt` or `sanitize_model_response`), **never reading or modifying project-wide Model Armor floor settings**.

> [!CAUTION]
> Never touch project-wide Model Armor `FloorSetting` resources inside a shared Google Cloud project. Bind every workload strictly to its own regional template (`projects/<PROJECT>/locations/us-central1/templates/<TEMPLATE_ID>`).

## Hands-On Execution Guide

Run these commands from the repository root:

```bash
# 1. Offline plan: SDP multi-cloud configs, DataPolicy v2, Break-It #8 diff & safety order ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.4_sdp_multicloud_discovery_datapolicy_v2_and_policy_tags/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run (us-central1 custom masking UDF + synthetic customer check)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.4_sdp_multicloud_discovery_datapolicy_v2_and_policy_tags/demo.py --sql-dry-run

# 3. Guarded LIVE-CORE execution (includes live Cloud DLP v2 -> Regional Model Armor preview)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.4_sdp_multicloud_discovery_datapolicy_v2_and_policy_tags/demo.py

# 4. Complete exercise.py / exercise.sql, then inspect solution.py --print-plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.4_sdp_multicloud_discovery_datapolicy_v2_and_policy_tags/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook covering SDP multi-cloud profiling, S3 detection math, `DataPolicy` v2, Spark compute delegation, **Break-It `#8`** taxonomy IAM drift reconciliation, and DLP-before-Model-Armor preview. |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI generating SDP discovery payloads (BQ/GCS/Vertex AI/S3), `DataPolicy` v2 specs, `taxonomies:import` REST request, Break-It `#8` audit, and live `screen_text_dlp_then_model_armor` execution. |
| [`exercise.py`](./exercise.py) | Hands-on stub (`--print-plan` prints TODOs; default raises `NotImplementedError`) to implement `audit_cross_region_policy_tag_parity()` and `s3_rare_pii_detection_probability()`. |
| [`solution.py`](./solution.py) | Complete reference solution detecting missing IAM bindings, missing `DataPolicy` v2 rules, and unattached replica columns after `taxonomies:import`. |
| [`demo.sql`](./demo.sql) | GoogleSQL defining a reusable custom email-masking UDF (`DataPolicy` v2 `CUSTOM_MASKING_ROUTINE` pattern) and deterministic `SHA256` masking query over synthetic `lakehouse_silver.customers`. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` guidance for tier-scoped masked customer views over `lakehouse_silver.customers` (`*.example.com` synthetic emails only). |
| [`solution.sql`](./solution.sql) | Reference SQL implementing persona-safe email masking, `SHA256` surrogate join tokens, and `INFORMATION_SCHEMA` policy-tag audit. |

## Production Verification Checklist

- [ ] SDP Discovery profiles cover BigQuery/BigLake, GCS, Vertex AI datasets/tuning jobs, and (with SCC Enterprise) Amazon S3 buckets (accounting for the `30 GB`/bucket heuristic sampling ceiling).
- [ ] BigQuery-managed Iceberg readers use Spark-BigQuery Connector compute delegation rather than direct GCS `roles/storage.objectViewer` bucket grants.
- [ ] Every cross-region `taxonomies:import` runs alongside IAM (`categoryFineGrainedReader`, `maskedReader`), `DataPolicy` v2, and column-attachment parity verification.
- [ ] All LLM/agent payloads run Cloud DLP v2 strictly before Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`), and project-wide Model Armor floor settings remain untouched.

## Official Documentation Links

- [Sensitive Data Protection Data Profiles](https://docs.cloud.google.com/sensitive-data-protection/docs/data-profiles)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [BigQuery Row-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Model Armor Prompt & Response Sanitization](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Knowledge Catalog Data Insights for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
