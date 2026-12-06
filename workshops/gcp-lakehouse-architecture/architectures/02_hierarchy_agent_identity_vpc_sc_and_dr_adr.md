# ADR 02 — Resource Hierarchy, Agent Identity, VPC-SC, FinOps & Managed DR

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (`Module 02 Reference Architecture`)
**Navigation:** [Architectures Hub](README.md) · [Blueprint 00](00_gold_standard_workshop_blueprint.md) · [Lecture 02](../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) · [Module 02](../02_resource_hierarchy_iam_finops_and_zero_trust/README.md)

## Context & Problem Statement

Enterprise Google Cloud Lakehouses serve heterogeneous consumers—human analysts, scheduled Apache Spark and Dataflow batch jobs, BI tools, cross-organization data partners, and autonomous or user-delegated AI agents—against shared Cloud Storage (`gs://`) and BigQuery Capacitor assets. Collapsing all resources into one project with standing admin roles, direct bucket IAM grants, shared service accounts, unverified perimeter changes, and single-region metadata creates five systemic production risks:

1. **Blast-radius and billing conflation:** Storage and compute bills cannot be cleanly separated by domain, and runaway domain queries exhaust shared quotas.
2. **Storage backdoor bypass:** Direct `roles/storage.objectViewer` bucket bindings bypass Iceberg REST table-level IAM policies.
3. **Agent credential replay & attribution blur:** Shared service accounts and exported keys hide which agent or human triggered a query and permit off-runtime token replay.
4. **Exfiltration, restore drift & GDPR ghost rows:** Unprotected APIs allow cross-project exfiltration; Secret Manager backup restores drop IAM and rotation configs; logical SQL `DELETE` leaves personal data inside Time Travel, Fail-Safe, Iceberg snapshots, and GCS Soft Delete.
5. **DR metadata-ahead-of-object skew:** Forced cross-region failover without checking object replication watermarks promotes Iceberg metadata referencing missing GCS Parquet files.

## Decision

Adopt a **four-layer Zero-Trust Lakehouse Control Plane** in `us-central1` (with opt-in Organization-level Terraform modules defaulting to `false` so single-project workshops remain frictionless):

1. **Split Storage-vs.-Compute Hierarchy & Private Network Fabric:** Place GCS HNS warehouse buckets, BigQuery datasets, and the Iceberg REST catalog under `platform-storage` folders/projects (`acme-storage-prod`), isolated from `domain-compute` projects (`acme-compute-*`) that carry BigQuery reservations, Managed Spark, and AI agents. Connect private runtimes over Shared VPC, Private Service Connect (`PSC`), and optional Secure Web Proxy (`SWP`), adopting **Bridge** multi-tenancy by default (Silo for regulated Tier-1 tenants; Pool only inside a single trust boundary).
2. **Catalog-Mediated Zero-Trust Identity:** Eliminate direct user/engine GCS bucket grants on Lakehouse warehouses and enforce **Credential Vending** (`X-Iceberg-Access-Delegation: vended-credentials`) alongside `etag`-guarded catalog/namespace/table ACLs. Use **IAM Agent Identity** (`GA` SPIFFE ID, X.509 certificate, `3LO` Auth Manager, dual attribution, `PAB`) instead of shared service accounts for AI agents, paired with default **Context-Aware Access** (`mTLS` + `RFC 9449 DPoP`) and **IAP for Agents** on Agent Gateway. Replace standing admin roles with **PAM JIT** entitlements and validate IAM refactors through **Policy Simulator** and **Policy Analyzer** (BigQuery export + Remote MCP).
3. **Dry-Run-First Perimeter, Automated Cryptography & Security Lakehouse:** Deploy **VPC-SC** perimeters in `Dry-Run` mode first (`infra/modules/org_hierarchy/main.tf`), dual-listing `bigquery.googleapis.com` and `storage.googleapis.com` in both `restrictedServices` and `vpcAccessibleServices` for Knowledge Catalog, adding `containerfilesystem.googleapis.com` when Image Streaming is active, and testing `restricted.googleapis.com` separately. Default to **Cloud KMS Autokey** (`Multi-tenant Cloud HSM`, `AES-256-GCM`), upgrading to **Single-tenant HSM** or **Cloud EKM + KAJ + Access Transparency** for sovereign mandates. Store connector secrets in **Regional Secrets**, wrap Secret Manager backup restores in IaC playbooks that re-apply IAM/rotation/`expireTime`/Pub/Sub/CMEK, pair Iceberg snapshot expiry with **AEAD crypto-shredding**, and centralize telemetry in **Log Analytics (`_AllLogs`) + Google SecOps (`udm_events`) + Cloud Asset Inventory (`CAI`)**.
4. **Unified `FOCUS` FinOps, App Hub & Guarded Managed DR:** Enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor) for on-demand queries to respect the `10 MiB`/table join floor, route steady workloads onto **BigQuery Editions** with CUDs and autoscaling caps, standardize chargeback via `JOBS_BY_FOLDER`/`JOBS_BY_ORGANIZATION` + Cloud Billing **`FOCUS`** exports + **FinOps Hub** + non-destructive Pub/Sub budget circuit breakers, register topology in **App Hub**, and guard Lakehouse **Managed DR** Hard Failovers with `conditionalFailoverReplicationTime` checks against GCS replication lag.

## Target System Topology

```mermaid
flowchart LR
    subgraph Callers["Identity & Edge Plane"]
        HU["Human Analyst<br/>(PAM JIT + UAP + IAP)"]
        AG["AI Agent Runtime<br/>(SPIFFE Agent ID + 3LO + mTLS)"]
        GW["Agent Gateway + IAP for Agents<br/>(RFC 9449 DPoP + Agent Registry)"]
        AG --> GW
    end

    subgraph Compute["Domain Compute Project (us-central1)"]
        BQJ["BigQuery Jobs / Edition Slots<br/>(x-goog-user-project + 50 MiB Floor)"]
        SPK["Managed Spark (Private VPC)<br/>(Shared VPC + PSC + SWP)"]
    end

    subgraph Perim["VPC-SC Perimeter (Dry-Run -> Enforced)"]
        CAT["Lakehouse Iceberg REST Catalog<br/>(etag ACLs + Credential Vending)"]
        STOR["Storage Host Project<br/>(GCS HNS + Managed Folders + BQ Storage)"]
        KMS["Cloud KMS Autokey / EKM + KAJ<br/>& Regional Secret Manager"]
        CAT -- "Short-lived downscoped GCS token" --> STOR
        STOR --- KMS
    end

    subgraph Obs["Security Lakehouse, FinOps & DR"]
        SEC["Log Analytics _AllLogs · SecOps udm_events<br/>CAI Export · SCC DSPM · Audit Manager"]
        FIN["FOCUS Billing Export · FinOps Hub<br/>Pub/Sub Budget Breakers · App Hub"]
        DR["Secondary Region DR Catalog<br/>(conditionalFailoverReplicationTime)"]
    end

    HU --> BQJ
    GW --> BQJ
    BQJ --> CAT
    SPK --> CAT
    CAT -. "Cloud Audit Logs" .-> SEC
    BQJ -. "JOBS_BY_FOLDER + FOCUS" .-> FIN
    STOR -. "Async / Turbo Replication" .-> DR
```

## Rejected Alternatives

| Alternative Considered | Reason Rejected | Condition to Revisit |
| :--- | :--- | :--- |
| **Single Monolithic Lakehouse Project** | Conflates storage and compute bills, breaks slot/quota blast-radius isolation, and tempts teams into project-wide IAM grants. | Acceptable only for single-learner ephemeral sandboxes (like the workshop's core `us-central1` default). |
| **Direct GCS Bucket IAM per Team (`objectViewer`)** | Bypasses Iceberg REST table-level IAM (`Break-It #3`) and forces bucket sprawl across hundreds of tables. | Use GCS Managed Folders (`UBLA`) strictly for non-Iceberg unstructured object prefixes. |
| **Shared Service Accounts for AI Agents** | Prevents per-agent revocation, blurs audit attribution under delegated user flows, and exposes impersonation paths. | Reserve service accounts strictly for deterministic batch ETL, CI/CD, and infrastructure jobs. |
| **VPC-SC Perimeter Bridges for All Cross-Domain Sharing** | Bridges are strictly bidirectional, restricted to projects in the same org and same scoped access policy, and cannot scope down to individual API methods. | Prefer directional Ingress/Egress rules supporting least-privilege methods, cross-org sharing, and SPIFFE agent principals. |
| **BigQuery RLS for Cross-Organization Multi-Tenancy** | Side-channel timing/error inference risks cross-org leakage when untrusted tenants write arbitrary SQL. | Use Analytics Hub Data Clean Rooms with `WITH DIFFERENTIAL_PRIVACY` or Confidential Space TEEs (Module `03`). |
| **Blunt Billing-Account Unlinking on Budget Alert** | Immediately shuts down production databases, KMS access, and logging pipelines during a benign traffic spike. | Cap reservation `autoscale.max_slots`, enforce custom query quotas, and trigger App Hub / PagerDuty escalation instead. |

## Seven-Dimension Spine Placement

| # | Dimension | Module `02` Binding Invariant |
| :---: | :--- | :--- |
| **1** | **Storage & Format Physics** | Warehouse buckets enforce `UBLA = true`, `public_access_prevention = "enforced"`, and `HNS = true`; Managed Folders cover raw prefixes; Turbo Replication narrows DR object skew. |
| **2** | **Identity, Zero-Trust & FinOps** | Primary owner: split projects, UAP, IAM Agent Identity, CAA (`mTLS`/`DPoP`), IAP for Agents, Credential Vending, PAM JIT, VPC-SC, KMS Autokey/EKM, Secret Manager, `FOCUS` FinOps, App Hub, Managed DR. |
| **3** | **Medallion & Data Sharing** | Bridge multi-tenancy separates physical Tier-1 tenant isolation from logical internal Bronze/Silver/Gold views; cross-org sharing escalates to Clean Rooms. |
| **4** | **Governance, Quality & Lineage** | Knowledge Catalog VPC-SC dual-lists `bigquery.googleapis.com` and `storage.googleapis.com`; CAI + Policy Analyzer + `_AllLogs` continuously verify access compliance. |
| **5** | **Multi-Engine, Streaming & Serving** | Spark, Flink, and Trino (`481+`) authenticate via Iceberg REST Credential Vending; Dataflow disables Vertical Autoscaling when `vpcAccessibleServices` is enabled. |
| **6** | **Orchestration, Borderless & Migration** | Cloud Composer 3 Private IP restricts public PyPI and uses `ANY_IDENTITY` for web UI VPC-SC rules; Regional Secrets align with federated catalog regions. |
| **7** | **Semantics, AI, AgentOps & AIOps** | Agents run under unique SPIFFE Agent Identities with `3LO` dual attribution, `PAB` ceilings, `DPoP` downstream proofs, and SCC Agent Platform Threat Detection. |

## Capacity Limits, Quotas & Operational Invariants

- **UAP (Preview):** Max `100` rules per policy; max `5` attached resources per UAP; max `5` UAPs bound per resource.
- **Lakehouse ACL Concurrency:** Always perform read-modify-write preserving the exact `etag` from `get-iam-policy`.
- **Credential Vending Scope:** Supported exclusively on the Apache Iceberg REST catalog endpoint (`biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog`); unsupported on Hive and legacy Custom BigQuery catalog endpoints.
- **VPC-SC Empirical Verification Note:** Dry-Run does **not** test `restricted.googleapis.com`. Keep BigQuery edition and catalog creation-order interactions under enforced VPC-SC empirically verified per environment before production enforcement (pending live sandbox probe).
- **Secret Manager Backup & Restore (Preview):** `180`-day default backup expiry; restore drops IAM, rotation, `expireTime`/`ttl`, and Pub/Sub topics and requires explicit CMEK re-selection.
- **GDPR Erasure Window:** Default ghost-row retention spans `max(5d Iceberg GC, 7d BQ Time Travel + 7d BQ Fail-Safe, 7d GCS Soft Delete) = 14 days` unless superseded by AEAD per-subject crypto-shredding.
- **Google SecOps Export Tiers:** Use **BYOBQ** (`datalake.udm_events`, customer-paid storage/compute, CMEK GA) on Standard/Enterprise, and **Advanced BigQuery Export** (`secops_linked_datalake.events`, Preview, partitioned on `hour_time_bucket`, `< 5 min` target freshness, Google-absorbed storage/FGDML merge cost) on Enterprise Plus; note SOAR `search_everything_db` is excluded from the linked dataset.
- **Cloud Billing `FOCUS` & Pub/Sub Breakers:** Wrap `gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>.gcp_billing_export_focus_<BILLING_ACCOUNT_ID>` (zero storage cost; multi-region `US`/`EU` backfills from start of prior month) in BigQuery views alongside `cud_subscriptions_export`; enable at least one threshold rule **and** one email option so Pub/Sub payloads include `alertThresholdExceeded` and `forecastThresholdExceeded`.
- **Google-Managed MCP Servers & Agent Registry:** Google Cloud remote MCP servers register exclusively in `global` (regional IAP lookups return `NOT_FOUND`) and require `roles/mcp.toolUser` in addition to underlying data-plane IAM roles.
- **BigQuery On-Demand Billing Floor:** `10 MiB` (`10,485,760` bytes) minimum per referenced table; `lakehouse_lab` enforces `MIN_BYTES_BILLED = 52_428_800` (`50 MiB`).
- **IAM Policy Simulator:** Replays up to `90` days of historical access activity; low-frequency quarterly jobs outside `90` days still require Policy Analyzer + code-owner review.
- **Opt-In IaC Alignment:** Implemented cleanly across [`infra/modules/org_hierarchy/main.tf`](../infra/modules/org_hierarchy/main.tf) (`enable_org_hierarchy = false`) and [`infra/modules/spark_network/main.tf`](../infra/modules/spark_network/main.tf) (`enable_spark_network = false`), with zero static service account key resources.

## Role Separation & Control-Plane IAM Matrix

Each administrative persona operates inside an explicit trust boundary with zero overlapping standing privileges across storage custody, encryption key administration, and compute consumption:

| Persona / Identity | Storage Project (`acme-storage-prod`) | Compute Project (`acme-compute-*`) | Security / KMS Project | Elevation Mechanism |
| :--- | :--- | :--- | :--- | :--- |
| **Domain Data Analyst** | `roles/biglake.viewer` (table ACL + Credential Vending) or `roles/bigquery.dataViewer` (dataset/view) | `roles/bigquery.jobUser` | None | Google Group + UAP / IAM Conditions |
| **Platform Storage Admin** | `roles/biglake.admin` + `roles/storage.admin` (on-demand only) | None | Request Autokey CMEK only (no KMS admin) | **PAM JIT** (`<= 3600s`, manual approval + justification) |
| **Cloud KMS / Security Admin** | `roles/biglake.metadataViewer` + audit log read | Read-only CAI / `_AllLogs` | `roles/cloudkms.admin` + Access Context Manager admin | **PAM JIT** + quorum `2FA` on Single-Tenant HSM |
| **Batch ETL / Spark Pipeline** | `roles/biglake.editor` (Credential Vending) or Managed Folder IAM on raw prefixes | Dedicated workload SA (keyless WIF / attached SA) | `roles/secretmanager.secretAccessor` (regional secret) | Short-lived OAuth tokens; zero JSON keys |
| **Deployed AI Agent** | Table-level `roles/biglake.viewer` / `roles/bigquery.dataViewer` bounded by **PAB** | Unique **IAM Agent Identity** (SPIFFE ID + X.509) | `roles/mcp.toolUser` (global remote MCP) via Agent Gateway + IAP | Default **CAA** (`mTLS` + `RFC 9449 DPoP`) + `3LO` dual attribution |

## Phased Rollout, Rollback & Break-Glass Runbook

1. **Wave 1 — Hierarchy & Private Network Baseline (`Week 1`):** Enable baseline Organization Policies (`iam.disableServiceAccountKeyCreation`, `compute.skipDefaultNetworkCreation`, `compute.vmExternalIpAccess`, `storage.uniformBucketLevelAccess`), stand up `platform-storage` and `domain-compute` folders, and attach Shared VPC subnets with Private Google Access and optional SWP (`/23` proxy-only subnet).
2. **Wave 2 — Identity Modernization & Backdoor Closure (`Week 2`):** Enable Credential Vending on regional Iceberg REST catalogs, run Policy Analyzer BigQuery Export SQL (`02.2/demo.sql`) to identify every direct `roles/storage.objectViewer` binding, validate candidate removals with Policy Simulator (`90`-day replay), migrate non-catalog raw readers onto GCS Managed Folders, and convert standing `roles/biglake.admin` grants into PAM JIT entitlements.
3. **Wave 3 — VPC-SC Dry-Run, Cryptography & Security Lakehouse (`Weeks 3–4`):** Attach projects to a `Dry-Run` perimeter with Knowledge Catalog dual-listing (`bigquery.googleapis.com` and `storage.googleapis.com` in both `restrictedServices` and `vpcAccessibleServices`), verify `restricted.googleapis.com` separately on a canary subnet, enable Cloud KMS Autokey and regional Secret Manager backup-restore IaC hooks, link `_AllLogs` to BigQuery, and connect Google SecOps (`datalake.udm_events` or `secops_linked_datalake.events`) plus CAI exports.
4. **Wave 4 — FinOps Automation & DR Failover Drills (`Week 5`):** Deploy `FOCUS` BigQuery reporting views, configure Pub/Sub budget circuit breakers (verifying email notification + threshold rule pairing), register topology in App Hub, and rehearse both Soft (`RPO = 0`) and `conditionalFailoverReplicationTime`-guarded Hard Managed DR failover before declaring production readiness.

### Rollback & Break-Glass Triggers

- **Perimeter Rollback:** If an enforced VPC-SC policy triggers unexpected `PERMISSION_DENIED` spikes (`status.code = 7` with `vpcServiceControlsUniqueIdentifier` in `_AllLogs`), temporarily append a scoped directional egress/ingress rule or revert the offending service back to the explicit `spec` Dry-Run block rather than deleting the entire perimeter.
- **Secret Restore Recovery:** Immediately after restoring any regional Secret Manager backup, run the idempotent Terraform/IaC reconciliation step to reinstate IAM, `rotation_period`, `expireTime`/`ttl`, Pub/Sub topics, and target regional CMEK before unpausing dependent ETL pipelines.
- **DR Failover Abort:** Abort any automated Hard Failover when secondary catalog metadata timestamp exceeds the GCS object replication watermark (`T_meta > T_gcs`); fall back to read-only pinned snapshot queries at `max(snapshot_ts <= T_gcs)` until Turbo/async replication closes the gap.

## Verification Gates & Acceptance Criteria

- **Static IaC Gate:** Zero static service account key resources; all four opt-in Terraform module flags (`enable_org_hierarchy`, `enable_spark_network`, `enable_composer3`, `enable_cross_cloud_federation`) default to `false`; `auto_create_network = false`; SWP proxy-only subnet prefix `<= /23`.
- **SQL & Billing Safety Gate:** Every on-demand workshop query passes `lakehouse_lab.sql_guard.validate_sql_guardrails()` and sets `maximum_bytes_billed >= 52_428_800` (`50 MiB`); all REST calls send `x-goog-user-project`.
- **Auditability Gate:** `100%` of AI agent calls produce either SPIFFE ID attribution (autonomous) or dual agent-plus-human attribution (`3LO`), and every PAM elevation records justification plus approver identity in Cloud Audit Logs.

## Consequences

- **Positive:** Eliminates direct-bucket ACL bypasses, delivers cryptographic agent attribution and replay protection, prevents surprise IAM outages and DR `404`s, provides cross-cloud-portable `FOCUS` cost accounting, and achieves immediate logical GDPR erasure via AEAD crypto-shredding.
- **Trade-offs & Costs:** Requires disciplined Terraform/CI/CD automation to synchronize split-project IAM, `etag` ACL updates, Secret Manager restore playbooks, and VPC-SC ingress/egress rules. Cloud EKM introduces external-network latency and availability coupling on cryptographic unwrap operations.

## Official Documentation

- [Terraform support for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/terraform-support) · [Authenticate to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/authentication) · [IAM and access control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) · [Lakehouse IAM roles](https://docs.cloud.google.com/lakehouse/docs/iam-roles) · [About credential vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending) · [Enable credential vending](https://docs.cloud.google.com/lakehouse/docs/enable-credential-vending) · [Manage table ACLs](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl) · [View Lakehouse audit logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs) · [About managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/about-managed-disaster-recovery) · [Use managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/use-managed-disaster-recovery)
- [Unified Access Policies](https://docs.cloud.google.com/iam/docs/unified-access-policies) · [Compare Agent Identity and Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts) · [Context-Aware Access for Agents](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security) · [IAP for Agents](https://docs.cloud.google.com/iap/docs/agent-overview) · [Privileged Access Manager](https://docs.cloud.google.com/iam/docs/pam-overview)
- [VPC Service Controls](https://docs.cloud.google.com/vpc-service-controls/docs/overview) · [Cloud KMS Autokey](https://docs.cloud.google.com/kms/docs/autokey-overview) · [Secret Manager](https://docs.cloud.google.com/secret-manager/docs) · [Security Command Center](https://docs.cloud.google.com/security-command-center/docs) · [Google SecOps BigQuery Export](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export)
- [BigQuery Editions](https://docs.cloud.google.com/bigquery/docs/editions-intro) · [BigQuery Reservations](https://docs.cloud.google.com/bigquery/docs/reservations-intro) · [Cloud Billing `FOCUS` Export](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export) · [FinOps Hub](https://docs.cloud.google.com/billing/docs/how-to/finops-hub)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
