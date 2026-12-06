# Cheatsheet 02 — IAM, Agent Identity, VPC-SC, SecOps, FinOps & Managed DR Checklist

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Module `02` (`02.1`–`02.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 02](../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) | [ADR 02](../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Day-0 to Day-2 zero-trust security, multi-tenant resource hierarchy, IAM Agent Identity, VPC Service Controls, encryption, GDPR erasure, Security Data Lakehouse, `FOCUS` FinOps, and Managed Disaster Recovery checklist.

## 1. Resource Hierarchy & Multi-Tenancy Patterns

Separate **Storage Projects** (buckets, KMS keys, catalogs, authoritative tables) from **Compute Projects** (BigQuery slot reservations, Managed Spark, Dataflow, Composer 3, AI agents) under domain folders so blast radius, billing chargeback, and IAM stay cleanly isolated.

| Pattern | Isolation Boundary | Operational Cost | Best-Fit Scenario |
| :--- | :--- | :--- | :--- |
| **Silo** | Dedicated project + bucket + dataset + CMEK key per tenant | Highest (per-tenant Terraform & quota tracking) | Regulated enterprise customers requiring cryptographic isolation or sovereign residency |
| **Pool** | Shared project + shared tables partitioned by `tenant_id` + RLS | Lowest (pooled slots and compaction) | High-count SaaS analytics with thousands of small tenants |
| **Bridge** | Shared platform networking/catalog; dedicated Managed Folders, datasets, or CMEK keys for tier-1 tenants | Balanced | Mixed enterprise portfolios combining standard SaaS and regulated-tier accounts |

### Core Networking Primitives

- **Shared VPC:** Central host project owns subnets, firewall rules, and Cloud NAT; Lakehouse compute service projects attach strictly to Private Google Access (`PGA`) subnets.
- **Private Service Connect (`PSC`):** Private RFC 1918 endpoints for Google APIs and cross-VPC/partner services without VPC peering transitivity limits.
- **Secure Web Proxy (`SWP`):** Explicit FQDN/URL-allowlisted egress for Managed Spark and Composer 3 jobs fetching approved packages (optional `enable_secure_web_proxy = true` in `infra/modules/spark_network/`).
- **Zero Static Keys:** Enforce `constraints/iam.disableServiceAccountKeyCreation`; use ADC, Workload Identity Federation (`WIF`), Credential Vending, and short-lived OAuth/OIDC tokens.

## 2. IAM, UAP, Agent Identity, Credential Vending & PAM Matrix

| Control | Scope / Launch Note | Key Quotas & Mechanics | Anti-Pattern / Break-It Trap |
| :--- | :--- | :--- | :--- |
| **IAM Allow + Deny Policies** | Org / Folder / Project | Deny always overrides Allow; target permissions such as `storage.objects.get` with principal exemptions (`exceptionPrincipals`). | Relying solely on Allow policies when broad legacy roles exist on parent folders. |
| **Unified Access Policies (`UAP`)** | Preview | Up to `100` rules and `5` policy bindings for centralized allow/deny governance across identity and network context. | Exceeding binding caps by attaching per-user instead of per-group/tag policies. |
| **IAM Agent Identity** | GA (`SPIFFE` ID) | First-class workload principal (`principal://...`) for agents; supports **3LO Auth Manager** user delegation, **dual attribution** (agent + end user in Audit Logs), and **Principal Access Boundary (`PAB`)**. | Sharing one generic Compute Engine default service account across multiple domain agents. |
| **Context-Aware Access (`CAA`) for Agents** | `caa-agent-security` | Enforces `mTLS` device/workload proof and **RFC 9449 DPoP** sender-constrained tokens so stolen bearer tokens fail outside the bound key pair. | Passing unconstrained long-lived bearer tokens to third-party MCP servers. |
| **IAP for Agents** | Ingress & egress (`Agent Gateway`) | Applies identity-aware access policies and Model Armor inspection in front of agent-to-agent and agent-to-MCP traffic. | Applying regional IAP policies to Google-managed remote MCP servers (which register only in `global`). |
| **Lakehouse ACLs + Credential Vending** | Catalog / Namespace / Table | Optimistic concurrency via **`etag`** on `setIamPolicy`; `CREDENTIAL_MODE_VENDED_CREDENTIALS` returns short-lived, table-scoped GCS tokens via `X-Iceberg-Access-Delegation: vended-credentials`. | **Break-It `#3`:** Granting `roles/storage.objectViewer` directly on the GCS bucket creates a backdoor bypassing table ACLs and Credential Vending. |
| **Privileged Access Manager (`PAM`)** | Project / Folder / Org | Time-bound, justification-logged, approver-gated JIT elevation for break-glass `roles/biglake.admin` or `roles/bigquery.admin`. | Permanent standing admin roles assigned to human engineering accounts. |
| **Policy Simulator & Policy Analyzer** | Audit & pre-change testing | Replay historical access logs before tightening IAM; export Policy Analyzer results to BigQuery (`GCP_IAM_CONTEXT`) or query via Policy Analyzer MCP. | Tightening production bucket IAM without checking 90-day log replay first. |

```bash
# Inspect and revoke a direct bucket backdoor before enabling table-scoped Credential Vending (Break-It #3)
gcloud storage buckets get-iam-policy "gs://${GCS_BUCKET}" --format=json
gcloud storage buckets remove-iam-policy-binding "gs://${GCS_BUCKET}" \
  --member="user:analyst@example.com" \
  --role="roles/storage.objectViewer"
```

## 3. VPC-SC, Encryption, Secret Manager & GDPR Checklist

### VPC Service Controls (`Dry-Run` -> `Enforced`)

Always roll out VPC-SC in **Dry-Run mode** first, analyze `VPC_SERVICE_CONTROLS` audit logs in BigQuery Log Analytics, and promote to Enforced only after zero unintended violations:

- [ ] **VIP Routing Caveat:** Route private clients to `restricted.googleapis.com` (`199.36.153.4/30`) for VPC-SC-supported APIs; confirm API eligibility before blocking `private.googleapis.com`.
- [ ] **Image Streaming:** Include `containerfilesystem.googleapis.com` when GKE / serverless workloads use Image Streaming inside a perimeter.
- [ ] **Knowledge Catalog Dual-Listing:** Protect `dataplex.googleapis.com` **alongside** `bigquery.googleapis.com` and `storage.googleapis.com` in the same perimeter.
- [ ] **Dataflow Caveat:** Dataflow Vertical Autoscaling has restrictions inside strict perimeters; validate pipeline templates in Dry-Run before enforcing.
- [ ] **Cloud Composer 3:** Use Private IP (`composer3_enable_private_environment = true`) and configure minimal scoped ingress rules (avoid broad `ANY_IDENTITY` unless strictly scoped to required source/service accounts).
- [ ] **Borderless Cross-Cloud Connections:** Verify VPC-SC perimeter creation order and required BigQuery edition constraints in current Google Cloud documentation before provisioning federated connections inside an enforced perimeter.

### Encryption, Secrets & GDPR Erasure

| Control | Production Setting | Critical Caveat |
| :--- | :--- | :--- |
| **Cloud KMS Autokey** | Automated on-demand CMEK provisioning with separation of duties (`roles/cloudkms.admin` isolated in security project). | Single-tenant Cloud HSM supports dedicated FIPS 140-3 Level 3 hardware partitions. |
| **Cloud EKM + KAJ** | External keys outside Google Cloud with **Key Access Justifications** and **Access Transparency** logs. | External key unavailability pauses reads/writes; configure availability SLAs and runbooks. |
| **Secret Manager (Regional + Backup)** | Co-locate secrets in `us-central1` matching Lakehouse federated catalogs; enable automatic rotation. | **Break-It `#4a` (Restore Drift):** Restoring a Secret Manager backup **drops** IAM policies, rotation config, `expireTime`, and Pub/Sub topics, and requires re-selecting CMEK. Run post-restore IaC reconciliation immediately. |
| **GDPR Right to Erasure** | `DELETE` / `MERGE` rows -> expire Iceberg snapshots (`max-snapshot-age-ms`) & remove stale WAP tags/branches -> purge orphan files -> for immutable logs/backups, use **AEAD crypto-shredding** (`AEAD.ENCRYPT` with per-subject keysets). | Deleting rows in Iceberg without snapshot expiration leaves "ghost rows" readable via time travel. |
| **Sovereign Controls & Audit Manager** | Assured Workloads + Sovereign Controls for EU/regional residency; Audit Manager exports continuous compliance evidence. | Pair with Security Command Center **DSPM** and **Agent Platform Threat Detection**. |

## 4. Security Data Lakehouse (`Log Analytics` + `Google SecOps` + `CAI`)

| Source / Export Model | Dataset & Primary Tables | Cost & Freshness Profile |
| :--- | :--- | :--- |
| **BigQuery Log Analytics** | Linked dataset over regional log bucket (`_AllLogs`, `_Default`) | Zero log-copy SQL over Cloud Audit Logs (`GCP_CLOUDAUDIT`), VPC-SC violations, and Data Access logs. |
| **Cloud Asset Inventory (`CAI`)** | `gcloud asset export --bigquery-table=...` | Point-in-time resource & IAM policy inventory joined with audit activity. |
| **SecOps BYOBQ** *(Standard & Enterprise)* | Customer project `datalake`: `udm_events`, `udm_events_aggregates`, `entity_graph`, `rule_detections`, `ioc_matches`, `ingestion_metrics` | Customer pays storage + query compute; CMEK GA; not available on Enterprise Plus. |
| **SecOps Advanced BigQuery Export** *(Enterprise Plus, Preview)* | Read-only linked dataset `secops_linked_datalake`: **`events`** (partitioned by `hour_time_bucket`, clustered on `hour_time_bucket, log_type, event_type, id`) | SecOps absorbs storage, streaming, and FGDML dedup costs; customer pays query compute only; `< 5 min` target freshness (`~4 hr` batch for `entity_graph`). |
| **Lakehouse Security Context Feeds** | `GCP_BIGQUERY_CONTEXT`, `GCP_IAM_CONTEXT`, `GCP_DLP_CONTEXT` | Maps table admins alongside predicted SDP InfoTypes inside SecOps UDM entity graph for YARA-L 2.0 correlation (up to `14`-day match windows). |

## 5. FinOps, `FOCUS` Billing Export & Managed Disaster Recovery

### BigQuery Editions & Formula #5 (`10 MiB`/Table Join Billing Floor)

| Compute Model | Illustrative List Rate (`2026-11-26`) | When to Pick |
| :--- | :--- | :--- |
| **On-Demand** | `$6.25 / TiB` (`10 MiB` min per referenced table) | Spiky exploratory analytics, small/medium workloads, dev/test with strict `maximum_bytes_billed`. |
| **Standard Edition** | `$0.04 / slot-hour` (autoscaling, no CUD) | Predictable SQL workloads without Enterprise governance/BI Engine/MV Replica features. |
| **Enterprise Edition** | `$0.06 / slot-hour` (`1-yr`/`3-yr` CUD eligible) | Production Lakehouse needing row/column security, ML, BI Engine, and autoscaling reservations. |
| **Enterprise Plus Edition** | `$0.10 / slot-hour` (`1-yr`/`3-yr` CUD eligible) | Managed DR, CMEK, Assured Workloads, FedRAMP/sovereign compliance, and maximum slot pools. |

- **Formula #5 (`bigquery_join_billing_floor`):** A query joining `5` tiny `100 KiB` dimension tables bills **`5 * 10 MiB = 50 MiB`** minimum on-demand (explaining why `lakehouse_lab.config.MIN_BYTES_BILLED = 52_428_800` and `DEFAULT_MAX_BYTES_BILLED = 104_857_600`).
- **Chargeback & `FOCUS` Export:** Query `region-us-central1.INFORMATION_SCHEMA.JOBS_BY_FOLDER` / `JOBS_BY_ORGANIZATION` for job-level attribution. Enable **FOCUS Usage Cost (Preview)** (`gcp_billing_export_focus_<BILLING_ACCOUNT_ID>` inside the Google-managed immutable linked dataset `gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>`, zero storage fee; wrap in BigQuery views to isolate schema evolution). Multi-region (`US`/`EU`) backfills from the start of the previous month; single-region captures forward only.
- **FinOps Hub, CUDs & Budget Breakers:** Track FinOps score, idle/right-sizing recommenders, and Compute Flexible CUDs (`~28%` 1-yr / `~46%` 3-yr across Compute Engine, GKE, and Cloud Run). Distinguish **alerts-only budgets** (notify via email + Pub/Sub; enable at least one threshold rule + email option to populate `alertThresholdExceeded`) from **spend cap budgets** (50%/80%/100% alerts; auto-pause eligible project services at 100%). Group services under **App Hub** for application-scoped cost and SRE SLO tracking.

### Lakehouse Managed Disaster Recovery (Break-It `#4b`)

| Failover Mode | Mechanism | Consistency & Data-Loss Profile |
| :--- | :--- | :--- |
| **Soft Failover** | Waits for catalog metadata replication queue to drain and promotes secondary cleanly. | Zero catalog metadata loss (`RPO = 0` for committed metadata); use for planned drills and maintenance. |
| **Hard Failover** | Immediate promotion of secondary during primary region outage without waiting for primary. | Potential RPO gap bounded by replication lag; **pass `conditionalFailoverReplicationTime`** aligned with GCS Dual-Region Turbo Replication watermark so catalog pointers never jump ahead of replicated Parquet files (**metadata-ahead-of-GCS skew**). |

## Official Documentation

- [Lakehouse IAM & Access Control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) · [Credential Vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending) · [Manage Table ACLs](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl)
- [About Managed Disaster Recovery](https://docs.cloud.google.com/lakehouse/docs/about-managed-disaster-recovery) · [Use Managed Disaster Recovery](https://docs.cloud.google.com/lakehouse/docs/use-managed-disaster-recovery)
- [IAM Agent Identity vs. Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts) · [Unified Access Policies](https://docs.cloud.google.com/iam/docs/unified-access-policies) · [CAA for Agents](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security) · [IAP for Agents](https://docs.cloud.google.com/iap/docs/agent-overview)
- [VPC Service Controls](https://docs.cloud.google.com/vpc-service-controls/docs/overview) · [Cloud KMS Autokey](https://docs.cloud.google.com/kms/docs/autokey-overview) · [SecOps BigQuery Export](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export)
- [BigQuery Editions](https://docs.cloud.google.com/bigquery/docs/editions-intro) · [Cloud Billing FOCUS Export](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export) · [FinOps Hub](https://docs.cloud.google.com/billing/docs/how-to/finops-hub)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
