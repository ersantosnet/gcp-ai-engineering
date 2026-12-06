# Lesson 02.3 — VPC-SC, Cloud KMS, Secret Manager, GDPR & Security Lakehouse

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-OPT-IN` · **Writable Region:** `us-central1` · **Break-It Lab:** **Break-It `#4a` (VPC-SC Dual-List Trap, Secret Restore Drift & GDPR Ghost Rows)**
**Navigation:** [Previous: Lesson 02.2](../02.2_iam_uap_agent_identity_caa_iap_vending_and_pam/README.md) · [Module 02 Overview](../README.md) · [Lecture 02](../../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) · [ADR 02](../../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) · [Next: Lesson 02.4](../02.4_bigquery_editions_focus_finops_app_hub_and_managed_dr/README.md)

> **Math Intuition & Go Deeper:** Connect cryptographic key-domain isolation, retention-window bounds, and hash-based audit correlation to the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Hashing and Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb).

## 🧠 Intuition First

IAM checks the badge at the doorway; **VPC Service Controls (`VPC-SC`)** puts security glass around the building so nobody with a valid badge can toss boxes of data out the window into an external truck. Even when an attacker steals valid credentials or tricks an ETL script into running `CREATE TABLE external_attacker.exfil AS SELECT *`, an enforced VPC-SC perimeter stops the cross-project copy at the Google API edge.

Inside that glass, three subtle failure modes catch senior architects off guard: (1) flipping a **Dry-Run** perimeter straight to `restricted.googleapis.com` without separate VIP testing, (2) restoring a **Secret Manager** backup during an outage and discovering that IAM, rotation, expiration, and Pub/Sub hooks vanished, and (3) running a GDPR `DELETE` statement while customer PII lives on as **ghost rows** in BigQuery Time Travel, Fail-Safe, Iceberg snapshots, and Cloud Storage Soft Delete.

## Learning Objectives

1. Promote a **VPC-SC** perimeter safely from **Dry-Run** to **Enforced**, accounting for Knowledge Catalog service dual-listing, Image Streaming, Dataflow Vertical Autoscaling, Composer 3 Private IP, and the `restricted.googleapis.com` Dry-Run caveat.
2. Select among **Cloud KMS Autokey**, **Single-Tenant Cloud HSM**, and **Cloud EKM + Key Access Justifications (`KAJ`) + Access Transparency**.
3. Operate **Secret Manager Regional Secrets**, Pub/Sub rotation, and **Backup & Restore** while eliminating **restore drift**.
4. Eliminate **GDPR ghost rows** by combining **AEAD per-subject crypto-shredding** with snapshot, Time Travel, Fail-Safe, and Soft Delete expiration.
5. Correlate Lakehouse security posture across **Assured Workloads / Sovereign Controls**, **Audit Manager**, **SCC DSPM & Agent Platform Threat Detection**, **Log Analytics (`_AllLogs`)**, **Google SecOps (`udm_events` / BYOBQ)**, and **Cloud Asset Inventory (`CAI`) BigQuery Export**.

## 1. VPC Service Controls (`VPC-SC`): Dry-Run to Enforced

```mermaid
flowchart TB
    subgraph Ext["Outside Perimeter (Blocked by Default)"]
        ATT["External Project / Unapproved Egress"]
        PAR["Approved Partner / SAP BDC<br/>(Directional Ingress / Egress Rule)"]
    end

    subgraph Perim["VPC-SC Perimeter (Dry-Run -> Enforced · projects/PROJECT_NUMBER)"]
        RS["restrictedServices & vpcAccessibleServices:<br/>biglake · bigquery · storage (dual-listed!)<br/>dataplex · datalineage · dlp · secretmanager<br/>containerfilesystem (if Image Streaming)"]
        KMS["Cloud KMS Autokey / Single-Tenant HSM<br/>or Cloud EKM + KAJ + Access Transparency"]
        SM["Secret Manager Regional Secrets<br/>(us-central1 + Backup + SECRET_ROTATE)"]
        RS --- KMS
        RS --- SM
    end

    subgraph SecLake["Security Lakehouse (BigQuery)"]
        LA["Log Analytics (_AllLogs Linked Dataset)"]
        UDM["Google SecOps (udm_events / BYOBQ)"]
        CAI["Cloud Asset Inventory (CAI) Export"]
        SCC["SCC DSPM · Agent Threat Detection · Audit Manager"]
    end

    ATT -. "DENIED (VPC-SC violation ID)" .-> Perim
    PAR -- "Scoped method & SPIFFE/principal rule" --> Perim
    Perim -- "Cloud Audit Logs + Policy Denied" --> LA
    LA --> UDM
    CAI --> LA
    Perim --> SCC
```

### Critical VPC-SC Engineering Rules for Lakehouse Workloads

1. **Dry-Run Mode Caveat:** Dry-Run logs violations to Cloud Audit Logs without dropping traffic so you can collect required API methods iteratively. **Limitation:** Dry-Run **does not test** the impact of switching DNS/routing to the Restricted VIP (`restricted.googleapis.com`), which blocks unsupported Google APIs completely—always canary `restricted.googleapis.com` on a non-production subnet first.
2. **Directional Ingress/Egress Rules vs. Perimeter Bridges:** Prefer directional `from`/`to` **Ingress & Egress rules** (least-privilege per API method, works across different organizations and scoped access policies, supports **agent identities / SPIFFE** in Preview). **Perimeter Bridges** are strictly bidirectional, restricted to projects within the *same* organization and *same* scoped access policy, and cannot take folders or VPC networks.
3. **Knowledge Catalog Dual-Listing:** When protecting `dataplex.googleapis.com` (`Knowledge Catalog`), include **`bigquery.googleapis.com` and `storage.googleapis.com`** in **both** `restrictedServices` **and** `vpcAccessibleServices` to prevent internal control-plane pathway denials (aligned with [`infra/modules/org_hierarchy/main.tf`](../../infra/modules/org_hierarchy/main.tf)).
4. **Image Streaming:** Whenever GKE, Dataflow, or Managed Service for Apache Spark uses **Image Streaming**, add **`containerfilesystem.googleapis.com`** to the perimeter.
5. **Compute & Orchestration Constraints:** **Dataflow** supports GCS, BigQuery, Pub/Sub, Bigtable, and Spanner inside VPC-SC, **but cannot use Vertical Autoscaling** when `vpcAccessibleServices` is enabled. **Managed Service for Apache Airflow (`Cloud Composer 3`)** restricts public PyPI in Private IP mode and requires `ANY_IDENTITY` in ingress/egress rules for its Airflow web UI. `biglake.googleapis.com`, `bigquery.googleapis.com`, and `analyticshub.googleapis.com` are GA; authorized views enforce perimeters on both view and source projects.
6. **Creation-Order & BigQuery Edition Verification Note:** Because regional Lakehouse service-agent bootstrap sequencing and edition-scoped BigQuery features can interact differently with already-enforced VPC-SC perimeters, verify catalog creation order and target BigQuery Edition compatibility empirically in a Dry-Run/sandbox perimeter before production lock-down (kept cautiously scoped pending live empirical probe in your organization).

## 2. Cloud KMS Autokey, Single-Tenant HSM & Cloud EKM + KAJ

| Control | Key Isolation | Rotation & Provisioning | When to Choose |
| :--- | :--- | :--- | :--- |
| **Cloud KMS Autokey** | **Multi-tenant Cloud HSM** (`AES-256-GCM`) | On-demand key creation during BigQuery, GCS, or Secret Manager creation (`1`-year default rotation); auto-grants encrypt/decrypt IAM to service agents while preserving **separation of duties** (developers request keys; KMS admins control lifecycle). | Default CMEK tier for enterprise Lakehouse domains. |
| **Single-Tenant Cloud HSM** | Dedicated physical HSM cluster | Quorum-based two-factor authentication (`2FA`) using customer-held external control keys. | Financial/defense mandates forbidding shared HSM hardware. |
| **Cloud EKM + KAJ + Access Transparency** | External key-management partner (key material never enters Google) | Double-wraps internal Cloud KMS + external key; **Key Access Justifications (`KAJ`)** supplies a reason code per unwrap for automated allow/deny policy; paired with **Access Transparency** logs for Google admin actions. | Sovereign data-residency mandates requiring an external revocation kill-switch (BigQuery, GCS, Dataflow, Knowledge Catalog, Secret Manager, Gemini Enterprise Agent Platform). |

## 3. Secret Manager: Regional Secrets, Rotation & Restore Drift (`Break-It #4a`)

Store borderless federation OAuth client secrets and database credentials in **Regional Secrets** pinned to `us-central1` so secret material stays regional at rest, in transit, and in use. Enable automated credential rotation (`rotation_period` / `next_rotation_time`) emitting `SECRET_ROTATE` notifications to a Pub/Sub topic.

**Backup & Restore Drift Checklist (Preview, `180`-day default backup expiry):**

| Secret Attribute | Preserved on Restore? | Post-Restore Remediation Action |
| :--- | :---: | :--- |
| Secret version payloads | **Yes** | Verify checksum / smoke-test client login. |
| Enabled / disabled version states | **Yes** | Audit active version alias (`latest` vs. pinned integer). |
| Resource `labels` | **Yes** | Confirm FinOps/App Hub labels match Terraform state. |
| **IAM allow policies** | **NO (Dropped)** | Re-apply least-privilege `roles/secretmanager.secretAccessor` via IaC immediately. |
| **Rotation schedule** (`rotation_period` / `next_rotation_time`) | **NO (Dropped)** | Re-attach rotation configuration so credentials do not silently expire. |
| **Expiration** (`expireTime` / `ttl`) | **NO (Dropped)** | Re-apply TTL for ephemeral or compliance-bounded secrets. |
| **Pub/Sub notification topics** | **NO (Dropped)** | Re-bind `SECRET_ROTATE` / lifecycle topics. |
| **CMEK key binding** | **Re-select required** | Explicitly specify the target region's Cloud KMS / Autokey CMEK key on restore. |

## 4. GDPR Ghost Rows & AEAD Crypto-Shredding (+ Survival Formula)

A standard SQL `DELETE` removes rows only from the *active* table pointer. Erased personal data persists as **ghost rows** across every recovery layer until the longest window closes:

$$W_{\text{ghost}} = \max\left(T_{\text{iceberg}}, \quad T_{\text{tt}} + T_{\text{fs}}, \quad T_{\text{softdel}}\right)$$

```python
import numpy as np

# Default retention days: Iceberg auto-GC (5d, skipped if tags/branches pin!),
# BigQuery Time Travel (7d) + Fail-Safe (7d fixed), GCS Soft Delete (7d, up to 90d)
w_ghost_days = int(np.max([5, 7 + 7, 7]))  # 14 days (or longer if Iceberg tag pins snapshot!)
```

- **Hard-Deletion Layer:** Configure Iceberg snapshot expiration (`history.expire.max-snapshot-age-ms`, ensuring no forgotten WAP tags/branches block auto-GC), run periodic orphan-file cleanup, shorten BigQuery Time Travel (`2` days min where permitted; Fail-Safe remains fixed at `7` days), and align GCS Soft Delete with your regulatory erasure SLA.
- **Immediate Crypto-Shredding Layer (`AEAD`):** Store customer PII columns encrypted via BigQuery `AEAD.ENCRYPT` using a **per-subject Cloud KMS-wrapped keyset** (`KEYS.KEYSET_CHAIN`) held in an isolated `subject_keysets` table. Upon a verified GDPR Article 17 erasure request, delete the subject's keyset row (and expire `subject_keysets` snapshots): every historical ciphertext copy across Parquet files, snapshots, Time Travel, and Fail-Safe becomes cryptographically unrecoverable immediately without rewriting petabytes of storage.

## 5. Sovereign Controls, Audit Manager & Security Lakehouse

| Pillar | Google Cloud Service | Lakehouse Security Signal |
| :--- | :--- | :--- |
| **Sovereignty & Compliance** | **Assured Workloads / Sovereign Controls** + **Audit Manager** | Enforces regional data residency/personnel guardrails and generates continuous CIS, NIST, PCI, and ISO compliance evidence bundles. |
| **Posture & Agent Threats** | **Security Command Center (`SCC`) DSPM** + **Agent Platform Threat Detection** | Flags unencrypted sensitive assets (`SENSITIVE_DATA_CMEK_DISABLED`), public exposure, and anomalous AI agent tool/API patterns. |
| **Audit Telemetry (`_AllLogs`)** | **Cloud Logging Log Analytics** (BigQuery-linked dataset) | Queries `Admin Activity`, `Data Access`, `Policy Denied`, VPC-SC `vpcServiceControlsUniqueIdentifier`, and `biglake.googleapis.com` audit events directly in GoogleSQL. |
| **SIEM / Threat Hunting** | **Google SecOps (`Chronicle`)** — BYOBQ (`datalake.udm_events`) & Advanced Linked Dataset (`secops_linked_datalake.events`) | **BYOBQ** (Standard/Enterprise; not Enterprise Plus) exports `udm_events`, `entity_graph`, `rule_detections`, `ioc_matches`, and `ingestion_metrics` into a customer-managed `datalake` dataset (CMEK GA; you pay storage + compute). **Advanced BigQuery Export** (Enterprise Plus, Preview) streams via Storage Write API + Fine-Grained DML (`< 5 min` target freshness; Google covers storage/merge costs) into read-only `secops_linked_datalake.events` partitioned by `hour_time_bucket` and clustered on `(hour_time_bucket, log_type, event_type, id)` with VPC-SC, CMEK (Preview), DRZ, and Access Transparency (`FRIS`; excludes SOAR `search_everything_db`). |
| **Lakehouse Context & Agentic SOC** | Direct ingestion (`GCP_CLOUDAUDIT`, `GCP_BIGQUERY_CONTEXT`, `GCP_IAM_CONTEXT`, `GCP_DLP_CONTEXT`) + YARA-L 2.0 | Correlates table admins + SDP InfoTypes inside the Entity Context Graph (`GLOBAL_CONTEXT`, `ENTITY_CONTEXT`, `DERIVED_CONTEXT`) across up to `14`-day YARA-L 2.0 match windows; supports GCS v2 / event-driven feeds and Agentic SOC workflows (Triage & Investigation Agent `TIN`, `30`-day Threat Hunt Agent, and MCP-exposed Detection Engineering Agent). |
| **Configuration Graph** | **Cloud Asset Inventory (`CAI`) BigQuery Export** | Correlates daily resource/IAM/VPC-SC snapshots against `_AllLogs` access events to spot privilege escalation or unencrypted buckets. |

### Google SecOps BigQuery Export Model Comparison

Select the BigQuery export mode aligned with your Google SecOps license tier:

| Export Model | Eligible License Tiers | Dataset & Primary UDM Table | Storage & Merge Billing | Freshness & Key Constraints |
| :--- | :--- | :--- | :--- | :--- |
| **Bring Your Own BigQuery (`BYOBQ`)** | Standard & Enterprise (not Enterprise Plus) | Self-managed `datalake.udm_events` (+ `entity_graph`, `rule_detections`, `ioc_matches`, `ingestion_metrics`, enum maps) | Customer pays **both** storage and query compute | CMEK GA; you manage IAM (`bigquery.dataViewer`, `bigquery.jobUser`, `storage.objectViewer`). |
| **Advanced BigQuery Export (`Preview`)** | Enterprise Plus | Read-only linked dataset `secops_linked_datalake.events` (Storage Write API + `FGDML`) | Google covers storage, streaming & merge; customer pays **query compute only** | `< 5 min` target (`5–10 min` typical; `~4 hr` batch `entity_graph`); partition filter on `hour_time_bucket`; excludes SOAR `search_everything_db`. |
| **Legacy Google-Managed BigQuery** | Enterprise Plus | `datalake.events` | Google-managed | `~2 hr` latency; runs in dual-export mode during Advanced Export preview prior to deprecation. |

### YARA-L 2.0 & Security Lakehouse Troubleshooting

- **Missing internal Knowledge Catalog reads inside VPC-SC:** Confirm `bigquery.googleapis.com` and `storage.googleapis.com` appear in **both** `restrictedServices` and `vpcAccessibleServices`, not solely in `restrictedServices`.
- **Unexpected outages immediately after promoting Dry-Run + DNS VIP change:** Remember that Dry-Run skips testing `restricted.googleapis.com`; roll back the DNS zone swap first and inspect which API endpoint lacks Restricted VIP support.
- **GDPR audit finds old Iceberg Parquet files past `5` days:** Check for leftover Write-Audit-Publish (`WAP`) tags or branches (`refs` in Iceberg metadata)—automatic snapshot expiration skips tables holding tags or branches, and orphan files are never deleted by auto-GC.
- **Dataflow streaming pipeline fails startup under VPC-SC:** Disable Dataflow Vertical Autoscaling when `vpcAccessibleServices` is active, and add `containerfilesystem.googleapis.com` if Image Streaming is enabled.
- **High BigQuery scan cost on `secops_linked_datalake.events`:** Always filter on `hour_time_bucket`, leverage the `(hour_time_bucket, log_type, event_type, id)` cluster order, project explicit columns (never `SELECT *`), and join enum mapping tables only after aggregation.

## 6. Run the Lesson Artifacts

| File | Purpose | Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](demo.ipynb) | Five-badge notebook: VPC-SC perimeter auditor, Secret Manager restore-drift detector & GDPR ghost-row calculator | Open in Colab / BigQuery Studio / Jupyter |
| [`demo.py`](demo.py) | Validates `org_hierarchy` Dry-Run VPC-SC config, detects Secret restore drift (`Break-It #4a`), and computes $W_{\text{ghost}}$ | `.venv/bin/python -B demo.py --print-plan` |
| [`demo.sql`](demo.sql) | AEAD crypto-shredding schema + Log Analytics `_AllLogs` VPC-SC & `biglake.googleapis.com` correlation + SecOps `udm_events` / CAI join | `tools/.venv/bin/python -B tools/bq_dry_run.py demo.sql` |
| [`exercise.py`](exercise.py) / [`exercise.sql`](exercise.sql) | Implement `audit_vpc_sc_perimeter()` + `detect_secret_restore_drift()` and finish the `_AllLogs` + CAI violation query | `.venv/bin/python -B exercise.py` (raises `NotImplementedError`) |
| [`solution.py`](solution.py) / [`solution.sql`](solution.sql) | Complete verified reference implementation and SQL solution | `.venv/bin/python -B solution.py --print-plan` |

## Official Documentation

| Capability | Reference Link |
| :--- | :--- |
| Lakehouse Audit Logs | [View Lakehouse audit logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs) |
| VPC Service Controls | [VPC Service Controls overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview) |
| Cloud KMS Autokey | [Cloud KMS Autokey overview](https://docs.cloud.google.com/kms/docs/autokey-overview) |
| Secret Manager | [Secret Manager documentation](https://docs.cloud.google.com/secret-manager/docs) |
| Security Command Center | [Security Command Center documentation](https://docs.cloud.google.com/security-command-center/docs) |
| Google SecOps UDM | [Unified Data Model overview](https://docs.cloud.google.com/chronicle/docs/event-processing/udm-overview) |
| Google SecOps BigQuery Export | [Export Google SecOps data to BigQuery](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
