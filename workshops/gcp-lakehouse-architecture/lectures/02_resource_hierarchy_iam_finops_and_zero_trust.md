# Lecture 02 — Resource Hierarchy, IAM, FinOps & Zero-Trust

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Lectures Hub](README.md) · [Module 02 Overview](../02_resource_hierarchy_iam_finops_and_zero_trust/README.md) · [ADR 02](../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) · [Official References](../references/README.md)

## 🧠 Intuition First: The Vault, the Turnstile, the Armored Corridor, and the Meter

Think of an enterprise Google Cloud Lakehouse as a central mint that serves dozens of business departments and automated couriers simultaneously. Putting every department's queries, storage buckets, service accounts, and encryption keys inside a single project is like handing every courier the master vault key, removing the hallways, and putting one utility meter on the whole building. You cannot tell who spent the budget, one stolen badge empties the entire vault, and an accidental deletion sweeps across unrelated teams.

A production Lakehouse separates those concerns into four concentric rings:

1. **The Building Floor Plan (`02.1` — Hierarchy & Network):** Separate **storage-host projects** (the vault) from **domain-compute projects** (the reading rooms), linked over Shared VPC, Private Service Connect (`PSC`), and Secure Web Proxy (`SWP`).
2. **The Turnstile & Valet Badges (`02.2` — Identity & Credential Vending):** Stop handing direct Cloud Storage bucket roles to analysts or AI agents. Require human users, compute engines, and SPIFFE-backed AI agents to pass through IAM Allow/Deny, Unified Access Policies (`UAP`), Context-Aware Access (`mTLS` + `DPoP`), IAP for Agents, and the Lakehouse Iceberg REST catalog, which mints short-lived, path-downscoped GCS tokens (`Credential Vending`).
3. **The Armored Perimeter & Shredder (`02.3` — VPC-SC, KMS & Security Lakehouse):** Wrap APIs inside a VPC Service Controls (`VPC-SC`) perimeter (validated in Dry-Run before Enforced), control encryption roots with Cloud KMS Autokey or Cloud EKM + Key Access Justifications (`KAJ`), purge deleted personal data across every historical layer (AEAD crypto-shredding plus snapshot/Time Travel/Fail-Safe/Soft Delete expiration), and stream audit telemetry into BigQuery Log Analytics (`_AllLogs`) and Google SecOps (`udm_events`).
4. **The Sub-Meters & Backup Vault (`02.4` — FinOps, App Hub & Managed DR):** Bill compute where jobs execute (`JOBS_BY_FOLDER` / `JOBS_BY_ORGANIZATION`), unify cross-service spend in the Cloud Billing `FOCUS` schema, automate Pub/Sub budget circuit breakers, group services in App Hub, and design Lakehouse Managed Disaster Recovery (`DR`) around metadata-vs.-object replication skew.

## 1. Resource Hierarchy, Compute-Storage Split & Multi-Tenancy (`02.1`)

Google Cloud enforces inheritance top-down along `Organization -> Folders -> Projects -> Datasets / Buckets / Catalogs`. IAM Allow policies are additive downward, IAM Deny policies and Organization Policy constraints block disallowed capabilities downward, and Resource Manager tags flow down the tree to enable Attribute-Based Access Control (`ABAC`).

```mermaid
flowchart TB
    ORG["Organization<br/>(Root Org Policies, IAM Deny, Access Policy)"]
    F_PLAT["Folder: lakehouse-platform-storage<br/>(CMEK Keys, WORM & Managed Folders)"]
    F_COMP["Folder: lakehouse-domain-compute<br/>(BQ Reservations, Spark, AI Agents)"]
    F_SEC["Folder: lakehouse-security-ops<br/>(KMS, Log Analytics _AllLogs, CAI, SecOps)"]

    P_STOR["Project: acme-storage-prod<br/>GCS HNS + BQ Datasets + Iceberg REST Catalog"]
    P_RET["Project: acme-compute-retail<br/>Retail BQ Jobs, Spark Batches, ADK Agents"]
    P_FIN["Project: acme-compute-finance<br/>Finance BQ Jobs, Dedicated Slot Reservation"]
    P_NET["Project: acme-network-host<br/>Shared VPC, PSC Endpoints, SWP Gateway"]

    ORG --> F_PLAT
    ORG --> F_COMP
    ORG --> F_SEC
    F_PLAT --> P_STOR
    F_COMP --> P_RET
    F_COMP --> P_FIN
    F_SEC --> P_NET
    P_RET -. "x-goog-user-project + Credential Vending" .-> P_STOR
    P_FIN -. "x-goog-user-project + Reservation Pool" .-> P_STOR
```

### Why Separate Storage Projects from Compute Projects?

BigQuery and the Lakehouse Iceberg REST catalog decouple where bytes live from where execution is billed. When a Retail analyst runs a query in `acme-compute-retail` referencing a table in `acme-storage-prod`:

- **Storage charges** (GCS Standard/Autoclass, BigQuery Logical/Physical active & long-term bytes, Time Travel, Fail-Safe) land on `acme-storage-prod`.
- **Compute charges** (BigQuery on-demand bytes scanned, BigQuery Edition slots, Managed Spark DCUs, Dataflow vCPU/SECUs) land on `acme-compute-retail` via `x-goog-user-project` and job-project routing.
- **Quota isolation:** A runaway Retail ad-hoc query cannot starve Finance's slot reservation or concurrent-job quota, and Retail engineers never hold `roles/bigquery.admin` or `roles/storage.admin` on `acme-storage-prod`.
- **Least-privilege IaC alignment:** In this workshop, `infra/modules/org_hierarchy/` models `lakehouse_root`, `platform_storage`, and `domain_compute` folders plus `storage_host` and `compute_domain` split projects behind default-off `enable_org_hierarchy = false`.

### Private Networking: Shared VPC, PSC, and Secure Web Proxy

Modern Lakehouse engines run without external VM IP addresses (`constraints/compute.vmExternalIpAccess` + `constraints/compute.skipDefaultNetworkCreation`):

| Network Pattern | Role in Lakehouse Architecture | Key Operational Detail |
| :--- | :--- | :--- |
| **Shared VPC** | Centralizes subnet IPAM, firewall rules, Cloud Router, and Cloud NAT in a security-owned Host Project while compute Service Projects attach subnets. | Keeps Managed Spark shuffle traffic (`TCP`/`UDP`/`ICMP` intra-subnet) isolated from public internet routes. |
| **Private Service Connect (`PSC`)** | Publishes private RFC 1918 IP endpoints inside your VPC for Google APIs (`all-apis` or `vpc-sc` bundles) and cross-VPC producer services (Datastream, AlloyDB, Cloud SQL, partner catalogs). | Eliminates VPC peering transitivity limits and RFC 1918 CIDR overlap across business units. |
| **Secure Web Proxy (`SWP`)** | Managed regional L7 TLS egress proxy (`networkservices.googleapis.com`) enforcing URL/domain allowlists for outbound Python packages, webhooks, or SaaS APIs. | Requires a dedicated `REGIONAL_MANAGED_PROXY` proxy-only subnet (`/23` or larger), modeled in `infra/modules/spark_network/` (`enable_secure_web_proxy = false`). |

### Multi-Tenancy Archetypes: Silo, Pool, and Bridge

Multi-tenant SaaS analytics platforms and federated enterprise data meshes select from three isolation topologies:

| Archetype | Physical Layout | Isolation & Noisy-Neighbor Control | Cost & Operational Overhead | Best Fit |
| :--- | :--- | :--- | :--- | :--- |
| **Silo** | Dedicated project, bucket, KMS key, and slot reservation per tenant. | Maximum blast-radius, billing, CMEK revocation, and regulatory separation. | Highest fixed reservation waste and Terraform state fan-out (hits project quota at thousands of tenants). | Regulated enterprise tiers, sovereign banking, strict per-tenant Cloud EKM. |
| **Pool** | Shared project, shared dataset/Iceberg tables partitioned/clustered by `tenant_id`, enforced via Row-Level Security (`RLS`) or Authorized Views + AEAD per-tenant keys. | Logical isolation only; **never use BigQuery RLS across untrusted external organizations** (side-channel risk—use Analytics Hub Clean Rooms with Differential Privacy instead). | Lowest cost per tenant; ideal unit economics across thousands of SMB tenants. | Internal multi-team BI or SaaS backend-brokered apps where tenant identity is injected server-side. |
| **Bridge (Hybrid)** | Shared Bronze/compute slot pool with dedicated Silver/Gold datasets, GCS Managed Folders, or per-tenant projects for Tier-1 whales; shared pooled tables for long-tail tenants. | Balances dedicated compliance for regulated tenants against shared-capacity efficiency for small tenants. | Moderate orchestration complexity; relies on automated metadata tagging and Terraform modules. | Most enterprise B2B SaaS Lakehouses and Fortune 500 domain meshes. |

## 2. Zero-Trust IAM, Agent Identity, CAA, IAP & Credential Vending (`02.2`)

### Layered Policy Evaluation Order

When any principal invokes a Lakehouse API, Google Cloud evaluates policies in a strict precedence cascade:

1. **VPC Service Controls & Context-Aware Access:** Network perimeter, device/runtime attestation, certificate-bound mTLS, and DPoP token binding.
2. **Organization Policies & Custom Constraints:** Resource-configuration guardrails (`ALLOW`/`DENY` CEL on `CREATE`/`UPDATE`).
3. **Principal Access Boundary (`PAB`) Policies:** Defines the ceiling of resources a principal (including `iam.googleapis.com/AgentPoolIdentity`) is *ever* eligible to access, even if granted `roles/owner` elsewhere.
4. **IAM Deny Policies & UAP `DENY` Rules:** Explicit deny overrides every IAM Allow grant (including inherited project Owner).
5. **IAM Allow Policies, PAM JIT Grants & UAP `ALLOW` Rules:** Additive permissions evaluated with CEL IAM Conditions (`resource.matchTag()`, `request.time`, `resource.name`, `request.auth.access_levels`).

**Unified Access Policies (`UAP`, Preview)** consolidate `ALLOW` and `DENY` rules (up to `100` rules per policy) into a single reusable, decoupled policy object supporting `excludedPrincipals`, `excludedPermissions`, and rule-level conditions (`iap.googleapis.com` destinations GA; `iam.googleapis.com` resource tags and `eventarc.googleapis.com` messages Preview). A UAP takes effect only when bound to resources (up to `5` resources per UAP and `5` policies per resource) and inherits downward.

### IAM Agent Identity vs. Traditional Service Accounts

Autonomous and user-delegated AI agents introduce failure modes that shared service accounts were never built to solve: prompt injection can hijack tool calls, shared service accounts blur attribution across agents, and exported JSON keys leak indefinitely.

| Capability | Traditional Service Account | IAM Agent Identity (`GA`) |
| :--- | :--- | :--- |
| **Intended Workload** | Deterministic backend services, CI/CD, scheduled batch ETL. | Deployed AI agents on Gemini Enterprise Agent Platform. |
| **Cryptographic Identity** | Project-scoped email; optional user-managed keys (must be banned via Org Policy). | Unique, lifecycle-bound **SPIFFE ID** with auto-rotated X.509 certificate; **no long-lived keys**. |
| **Sharing & Impersonation** | Reusable across workloads; impersonable via `roles/iam.serviceAccountTokenCreator`. | Dedicated per agent by default; **cannot be shared or impersonated**. |
| **Delegated User Secrets** | Custom OAuth token storage inside app runtime. | **Agent Identity Auth Manager** (Preview) vaults API keys, 2LO, and user-delegated **3-legged OAuth (`3LO`)** tokens outside the model runtime. |
| **Audit Attribution** | Single service account principal in Cloud Audit Logs. | Agent SPIFFE ID for autonomous calls; **dual attribution** (agent + human user) for delegated `3LO` calls. |
| **Blast-Radius Ceiling** | IAM + VPC-SC + PAB. | Native integration with **Principal Access Boundary (`PAB`)**, **Agent Registry**, and **VPC-SC** (SPIFFE ingress/egress in Preview). |

### Context-Aware Access (`caa-agent-security`) & IAP for Agents

Two transport-and-gateway controls prevent stolen agent tokens from being replayed outside the trusted runtime:

1. **Context-Aware Access for Agents (`mTLS` + `RFC 9449 DPoP`):** Enabled by default on Gemini Enterprise Agent Platform, a Google-managed CAA policy binds workload access tokens to the agent's runtime X.509 certificate over **mutual TLS (`mTLS`)**. Because **Agent Gateway** (Preview) terminates `mTLS` to inspect MCP/tool traffic, CAA switches downstream enforcement to **Demonstrating Proof of Possession (`DPoP`, RFC 9449)**—verifying that the agent's authorization DPoP proof and the gateway's resource DPoP proof derive from the same private key inside the agent identity pool. Keep opt-out flags (`GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES`, `GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN`) at their secure defaults.
2. **IAP for Agents:** **Identity-Aware Proxy (`IAP`)** pairs with Agent Gateway to enforce IAM allow and deny policies against **Agent Registry** entries (MCP servers, destination agents, and external endpoints) across both `CLIENT_TO_AGENT` ingress and `AGENT_TO_ANYWHERE` egress.

### GCS Managed Folders, Lakehouse ACLs (`etag`) & Credential Vending

The **Lakehouse Iceberg REST catalog** enforces hierarchical IAM at three levels—**catalog**, **namespace**, and **table**—using `roles/biglake.admin`, `roles/biglake.editor`, `roles/biglake.viewer`, and `roles/biglake.metadataViewer`. Updates via `gcloud biglake iceberg {catalogs|namespaces|tables} set-iam-policy` require returning the exact **`etag`** read from `get-iam-policy` so concurrent CI/CD runs fail with optimistic-concurrency conflict (`ABORTED`) rather than silently overwriting another team's grant.

When **Credential Vending** is enabled at the catalog level (`X-Iceberg-Access-Delegation: vended-credentials`, supported on the Apache Iceberg REST catalog endpoint only—not Hive or legacy Custom BigQuery catalog endpoints), query engines authenticate to the catalog, which evaluates table IAM and returns a **short-lived, path-downscoped GCS access token** scoped strictly to that table's Cloud Storage prefix. End users and engines hold **zero direct bucket IAM permissions**. For raw unstructured files outside Iceberg, **GCS Managed Folders** (requiring Uniform Bucket-Level Access, `UBLA`, on either flat or HNS buckets) provide prefix-scoped IAM without spawning hundreds of buckets.

### PAM JIT, Policy Simulator & Policy Analyzer

- **Privileged Access Manager (`PAM`):** Replaces standing `roles/biglake.admin` or `roles/bigquery.admin` grants with time-bound entitlements (`max_request_duration`, e.g., `3600s`), required justifications, and single- or multi-party approvals backed by temporary IAM Condition bindings. PAM also supports agent identities as grant requesters/programmatic approvers (Preview) and can convert IAM Recommender excess-permission findings into JIT entitlements (Preview).
- **Policy Simulator:** Replays up to `90` days of historical access logs against a proposed IAM policy *before* rollout to quantify which principals would lose working permissions—catching broken ETL jobs before merge.
- **Policy Analyzer BigQuery Export & Remote MCP:** Answers *"who can access table X?"* and *"what can agent Y reach?"* across org hierarchies, exports continuous access snapshots into BigQuery tables for SQL regression checks, and exposes queryable tools through Google Cloud's IAM/Policy Analyzer remote MCP server.

### Break-It `#3` Forensics: The Direct Bucket Backdoor

Consider an organization that locks down `acme_prod.lakehouse_catalog.medallion.gold_payroll` with `roles/biglake.viewer` restricted to HR only, yet leaves a legacy `roles/storage.objectViewer` binding on `gs://acme-storage-prod-lakehouse-ws` for `group:all-analysts@acme.example.com`. An analyst cannot see `gold_payroll` via Iceberg REST (`403 PERMISSION_DENIED`), yet runs `gcloud storage cat gs://acme-storage-prod-lakehouse-ws/medallion/gold_payroll_a9f2/data/*.parquet` and reads every Parquet file directly!

**Root cause:** Cloud Storage object IAM and Iceberg REST catalog IAM are independent enforcement paths when direct bucket grants exist. **Fix:** Run Policy Analyzer to detect every non-service-agent principal holding `storage.objects.get`/`list` on the catalog warehouse bucket, verify proposed removal with Policy Simulator so legitimate non-catalog readers are not broken, revoke direct bucket grants, and enforce `Credential Vending` (`X-Iceberg-Access-Delegation: vended-credentials`).

## 3. VPC-SC, Cryptography, Secrets, GDPR & Security Lakehouse (`02.3`)

### VPC Service Controls (`VPC-SC`): Dry-Run to Enforced

IAM answers *who* may call an API; **VPC Service Controls** answers *where data may flow*—blocking an attacker (or misconfigured script) with valid stolen credentials from copying BigQuery tables or GCS objects to an external project.

- **Dry-Run Mode:** Logs hypothetical perimeter violations (`vpcServiceControlsUniqueIdentifier`) to Cloud Audit Logs without dropping production traffic. Collect observed API methods, author directional **Ingress & Egress rules** (preferred over bidirectional, same-org, same-policy **Perimeter Bridges**, which accept only projects—not folders or VPCs), and validate zero unexpected denials before promoting to Enforced mode. **Critical limitation:** Dry-Run mode **does not test** the impact of routing clients through the Restricted VIP (`restricted.googleapis.com`).
- **Lakehouse Service Nuances:**
  - `biglake.googleapis.com`, `bigquery.googleapis.com`, and `analyticshub.googleapis.com` are GA in VPC-SC; BigQuery jobs must execute in an in-perimeter project (or authorized egress project), and authorized views enforce perimeters on both view and source projects.
  - **Knowledge Catalog (`dataplex.googleapis.com`):** Must dual-list **`bigquery.googleapis.com` and `storage.googleapis.com`** in *both* `restrictedServices` and `vpcAccessibleServices` to avoid internal pathway rejections.
  - **Image Streaming:** Include **`containerfilesystem.googleapis.com`** whenever GKE, Dataflow, or Managed Spark workloads enable Image Streaming.
  - **Dataflow & Composer:** Dataflow cannot use **Vertical Autoscaling** when `vpcAccessibleServices` is enabled; Cloud Composer 3 Private IP mode restricts public PyPI and requires `ANY_IDENTITY` in ingress/egress rules for its Airflow web UI.
  - **Edition & Creation-Order Caution:** Verify catalog creation-order and BigQuery edition interactions with enforced VPC-SC perimeters empirically in a non-production sandbox before lock-down, because regional service agent provisioning and edition-scoped features vary across release stages (pending live empirical probe in target organizations).

### Cloud KMS Autokey, Single-Tenant HSM & Cloud EKM + KAJ

| Encryption Tier | Key Material Custody | Operational Profile | Compliance & Revocation |
| :--- | :--- | :--- | :--- |
| **GMEK** (Default) | Google-managed | Zero operational overhead; multi-tenant chunks encrypted with AES-256. | Standard baseline; no customer kill-switch. |
| **CMEK via Cloud KMS Autokey** | Google-hosted Multi-tenant Cloud HSM (`AES-256-GCM`, 1-year default rotation) | On-demand key creation during BQ/GCS/Secret Manager provisioning; auto-grants service agent IAM while preserving separation of duties (developers request keys without administering KMS). | Eliminates manual key-ring spreadsheets; supports logical tenant isolation. |
| **Single-Tenant Cloud HSM** | Dedicated physical HSM cluster | Quorum-based two-factor authentication (`2FA`) using external customer control keys. | Strict cryptographic and hardware tenant isolation. |
| **Cloud EKM + KAJ + Access Transparency** | Customer-controlled external KMS partner (never enters Google) | Double-wrapping (internal Cloud KMS + external key); **Key Access Justifications (`KAJ`)** attaches a reason code to every wrap/unwrap so your EKM approves or denies programmatically, paired with **Access Transparency** logs. | Immediate external revocation kill-switch; requires high-availability EKM connectivity to avoid Lakehouse outages. |

### Secret Manager Regional Secrets, Rotation & Restore-Drift (`Break-It #4a`)

Lakehouse federation connectors (OAuth client secrets, external database passwords) must reside in **Secret Manager Regional Secrets** co-located in `us-central1` to satisfy data residency and align with regional federated catalogs (Lesson `07.1`). Configure automated rotation schedules (`rotation_period` / `next_rotation_time`) emitting `SECRET_ROTATE` messages to Pub/Sub so Cloud Run jobs rotate credentials before expiry.

**Backup & Restore Drift Trap (Preview):** Regional Secret Manager backups capture point-in-time snapshots (`180`-day default expiration) protecting against accidental deletion, regional outages, or CMEK destruction. However, **restoring a backup into a new secret exhibits critical configuration drift:**

- **Preserved:** Secret payloads, enabled/disabled version states, and labels.
- **NOT Preserved (must be re-applied by IaC!):** IAM allow policies, rotation configuration (`rotation_period` / `next_rotation_time`), expiration settings (`expireTime` / `ttl`), and Pub/Sub notification topics. You must also explicitly **re-select the target CMEK key** on restore. Failing to re-apply IAM and rotation after a DR restore either breaks every ETL job (`403`) or silently leaves rotated credentials frozen indefinitely.

### GDPR Right-to-Erasure: Ghost Rows & AEAD Crypto-Shredding

Running `DELETE FROM silver.customers WHERE customer_id = 'C-42'` removes the row from *current* queries—yet the erased personal data survives as **ghost rows** across five immutable recovery layers:

1. **Apache Iceberg historical snapshots** (until `history.expire.max-snapshot-age-ms` elapses *and* no tags/branches pin the snapshot, plus orphan-file cleanup).
2. **BigQuery Time Travel** (`2` to `7` days configurable; default `7` days).
3. **BigQuery Fail-Safe** (non-configurable `7`-day disaster-recovery retention beyond Time Travel).
4. **Cloud Storage Soft Delete** (`7`-day default object retention, configurable up to `90` days) and Object Versioning.
5. **Backups & Table Snapshots / Clones** (independent retention lifetimes).

**Total Ghost-Row Survival Window (Operational Formula):**

$$W_{\text{ghost}} = \max\left(T_{\text{iceberg}}, \quad T_{\text{tt}} + T_{\text{fs}}, \quad T_{\text{softdel}}\right)$$

```python
import numpy as np

# Days: Iceberg snapshot expiry (5d), BQ Time Travel (7d) + Fail-Safe (7d), GCS Soft Delete (7d)
w_ghost_days = int(np.max([5, 7 + 7, 7]))  # 14 days without crypto-shredding
```

Pair physical snapshot expiration with **AEAD Crypto-Shredding** (`AEAD.ENCRYPT` / `AEAD.DECRYPT_STRING` using a KMS-wrapped per-subject keyset stored in an isolated key-mapping table): deleting the subject's keyset row renders ciphertext mathematically unrecoverable immediately across *every* historical snapshot, backup, and Fail-Safe block without rewriting petabytes of Parquet.

### Sovereign Controls, Audit Manager & Security Lakehouse (`Log Analytics` + `SecOps` + `CAI`)

Regulated organizations layer **Assured Workloads / Sovereign Controls** (enforcing EU/regional personnel, residency, and Org Policy guardrails) with **Audit Manager** (automated compliance evidence bundles mapped to CIS/NIST/PCI/ISO controls) and **Security Command Center (`SCC`)** (**DSPM** discovering unencrypted/exposed sensitive data such as `SENSITIVE_DATA_CMEK_DISABLED`, plus **Agent Platform Threat Detection** monitoring anomalous agent tool invocations).

To correlate security events at petabyte scale, build a **Security Lakehouse** inside BigQuery:

- **Cloud Logging Log Analytics (`_AllLogs`):** Link your regional log bucket to a BigQuery-linked dataset to query Cloud Audit Logs (`Admin Activity`, `Data Access`, `Policy Denied`, VPC-SC violations, and `biglake.googleapis.com` table-read events) with standard GoogleSQL.
- **Google SecOps (`Chronicle`) BigQuery Exports:** In **BYOBQ** (Standard & Enterprise tiers; not Enterprise Plus), SecOps populates a customer-managed `datalake` dataset (`udm_events`, `udm_events_aggregates`, `entity_graph`, `rule_detections`, `ioc_matches`, `ingestion_metrics`, plus enum mapping tables; CMEK GA; you pay storage and compute). On **Enterprise Plus**, **Advanced BigQuery Export** (Preview) streams via BigQuery Storage Write API with Fine-Grained DML (`FGDML`) into a read-only linked dataset `secops_linked_datalake` (table `events`, partitioned by `hour_time_bucket` and clustered on `(hour_time_bucket, log_type, event_type, id)`, `< 5 min` target freshness, Google covers storage/merge costs, VPC-SC/DRZ/FRIS Access Transparency supported; SOAR `search_everything_db` excluded). Direct ingestion pulls `GCP_CLOUDAUDIT`, `GCP_BIGQUERY_CONTEXT`, `GCP_IAM_CONTEXT`, and `GCP_DLP_CONTEXT` into YARA-L 2.0 rules (up to `14`-day match windows over the Entity Context Graph) and Agentic SOC triage (`TIN`, `30`-day Threat Hunt, and MCP-exposed Detection Engineering Agent).
- **Cloud Asset Inventory (`CAI`) BigQuery Export:** Export daily/continuous IAM policies, resource hierarchy graphs, and VPC-SC specs directly to BigQuery to join *who had permission* (`CAI`) against *who accessed the table* (`_AllLogs`).

## 4. BigQuery Editions, `FOCUS` FinOps, App Hub & Managed DR (`02.4`)

### BigQuery Pricing Models & Formula #5 (`10 MiB`/Table Join Billing Floor)

BigQuery offers **On-Demand** (`\$6.25 / TiB` scanned, illustrative reference rate) and three **Editions** capacity tiers (**Standard** `\$0.04`, **Enterprise** `\$0.06`, **Enterprise Plus** `\$0.10` per slot-hour) with baseline commitments (`1`-year / `3`-year CUDs on Enterprise & Enterprise Plus), autoscaling max-slot caps (`50`-slot increments), and idle-slot sharing across reservations inside the same admin project and region.

Under On-Demand pricing, BigQuery charges a **`10 MiB` (`10,485,760` bytes) minimum per referenced table**, even when each lookup table holds only a few kilobytes. Joining `N` tiny dimension tables multiplies that floor linearly (**Formula #5** in `lakehouse_lab/medallion_model.py`, connected to [Numerics and Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) and the [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)):

$$B_{\text{billed}} = \sum_{i=1}^{N} \max\left(b_i, \text{10 MiB}\right), \qquad C_{\text{USD}} = \frac{B_{\text{billed}}}{2^{40}} \times r_{\text{TiB}}$$

```python
import numpy as np

MIN_TABLE_BYTES = 10 * 1024 * 1024  # 10 MiB
table_bytes = np.array([4_096, 8_192, 16_384, 2_097_152], dtype=np.int64)
billed_bytes = int(np.sum(np.maximum(table_bytes, MIN_TABLE_BYTES)))  # 40 MiB (19x actual!)
```

Setting `maximum_bytes_billed = 10_485_760` on a 4-table join *fails immediately* because `4 * 10 MiB = 40 MiB > 10 MiB`—which is why `lakehouse_lab` enforces `MIN_BYTES_BILLED = 52_428_800` (`50 MiB` floor, `100 MiB` default).

### Chargeback, `FOCUS` Billing Export, FinOps Hub & Budget Circuit Breakers

- **Folder & Organization Chargeback:** Query `` `region-us-central1`.INFORMATION_SCHEMA.JOBS_BY_FOLDER `` or `JOBS_BY_ORGANIZATION` grouped by `project_id`, `reservation_id`, and `labels` (`cost_center`, `domain`, `pipeline`) to attribute `total_bytes_billed` and `total_slot_ms` back to business owners.
- **Cloud Billing `FOCUS` Export & CUD Metadata:** Alongside Standard (`gcp_billing_export_v1_*`), Detailed resource-level (`gcp_billing_export_resource_v1_*`), and `cloud_pricing_export`, Google exposes **`FOCUS` Usage Cost (Preview)** (`gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`) inside a Google-managed, immutable linked dataset `gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>` (**zero BigQuery storage charge**—query compute only; wrap in **BigQuery views** to insulate against schema evolution; multi-region `US`/`EU` backfills from the start of the previous month in up to `5` days, whereas regional records forward only), plus **`cud_subscriptions_export`** (Preview) capturing daily spend-based commitment snapshots (`cud_product`, `consumption_model`, `commitment_amount`, `term`, `state`).
- **FinOps Hub, CUDs & Gemini Cost Levers:** FinOps Hub aggregates idle cleanup, right-sizing, config changes, and CUDs (Resource-based up to `37%` 1-yr / `55%`–`70%` 3-yr; Compute Flexible `28%` 1-yr / `46%` 3-yr across GCE/GKE/Cloud Run), tracks **CUD Coverage** vs. **CUD Utilization** (`Savings programs` direct-discount model), computes a **FinOps score** + peer benchmark, and refreshes daily **Utilization insights** across the top `1,000` costliest underutilized resources (including App Hub apps). For AI-backed Lakehouse pipelines, combine **Flex PayGo** (`50%` off, `global` only, `X-Vertex-AI-LLM-Shared-Request-Type: flex`, eligible on `gemini-3.8-flash`), **Context Caching** (up to `90%` off), and **Batch Inference** (`50%` off, stacking with implicit caching on Gemini 3+ for a **`95%`** total cached-input discount).
- **Pub/Sub Budget Circuit Breakers & Spend Caps:** Pair **Alerts-only budgets** (or **Spend cap budgets**, which pause new usage for eligible services at `100%` of gross estimated list price after `50%`/`80%` warnings) with a Pub/Sub topic. Enable **at least one threshold rule AND one email notification option** so Cloud Billing populates `alertThresholdExceeded` and `forecastThresholdExceeded` (and exempt the topic project from `iam.allowedPolicyMemberDomains` if enforced). Trigger an idempotent Cloud Run function that (a) notifies FinOps/App Hub owners at `50%` and `80%`, and (b) caps reservation `autoscale.max_slots` or applies stricter custom quotas at `100%`—avoiding blunt `CloudBillingClient.updateProjectBillingInfo` unlinking on production databases.
- **App Hub:** Models Lakehouse services and workloads (Cloud Run jobs, GCS buckets, BigQuery pipelines, load balancers) as logical **Applications** with owner metadata (`criticality`, `environment`, `developerOwners`, `operatorOwners`) so SREs and FinOps share a single ownership graph during outages and chargeback reviews.

### Lakehouse Managed Disaster Recovery (`Break-It #4b`)

Lakehouse **Managed Disaster Recovery (`DR`)** asynchronously replicates Apache Iceberg REST catalog metadata across paired regions alongside Cloud Storage cross-region / dual-region bucket replication (e.g., Dual-Region **Turbo Replication** targeting a 15-minute RPO SLA for objects). Choosing between **Soft Failover** and **Hard Failover** defines the RPO/RTO trade-off:

| Failover Mode | Primary Region State Required | Data Loss (`RPO`) | Speed (`RTO`) | Primary Risk |
| :--- | :--- | :--- | :--- | :--- |
| **Soft Failover** (Planned / Graceful) | Primary reachable; quiesces writes and drains pending metadata replication to secondary. | **Zero metadata loss (`RPO = 0`)**. | Minutes (depends on replication backlog). | Cannot execute during a total unannounced primary region outage. |
| **Hard Failover** (Unplanned / Forced) | Primary unreachable; promotes secondary immediately at its last replicated state. | Unreplicated metadata committed after watermark may be lost (`RPO > 0`). | Fast (immediate secondary promotion). | **Metadata-ahead-of-GCS object skew!** |

**Break-It `#4b` — `conditionalFailoverReplicationTime` Skew:** Suppose catalog metadata at `12:05:00Z` already replicated to the secondary region referencing `data/part-0099.parquet`, while GCS asynchronous object replication lags behind at `12:03:10Z` (`part-0099.parquet` has not landed yet). Running an unguarded Hard Failover promotes the `12:05:00Z` snapshot pointing at a missing Parquet file—turning every read query into `404 FileNotFoundException`! **Fix:** Verify the GCS object replication watermark against catalog replication timestamp using **`conditionalFailoverReplicationTime`** (and pair critical catalogs with Turbo Replication) before promoting the secondary, ensuring promoted metadata never outruns durable storage objects.

## 5. Review Questions & Worked Answers

1. **Why does granting `roles/storage.objectViewer` on a Lakehouse warehouse bucket undermine table-level ACLs on the Iceberg REST catalog?**
   *Answer:* GCS evaluates bucket IAM independently of `biglake.googleapis.com`. Any principal with direct `storage.objects.get` can fetch Parquet and `metadata.json` files straight from `gs://`, bypassing Iceberg table ACLs. Remove direct user bucket grants and enable Credential Vending (`X-Iceberg-Access-Delegation: vended-credentials`).
2. **A team tests a new VPC-SC perimeter in Dry-Run mode for 14 days with zero violations, switches to Enforced mode *and* routes DNS to `restricted.googleapis.com`, and immediately breaks a service. Why?**
   *Answer:* VPC-SC Dry-Run logs perimeter violations against current API paths, **but does not test switching traffic to the Restricted VIP (`restricted.googleapis.com`)**, which drops unsupported APIs outright. Validate `restricted.googleapis.com` routing separately on a canary subnet before cutover.
3. **After restoring a regional Secret Manager backup into a new secret during a DR drill, Dataflow jobs fail with `403 PermissionDenied` and credentials stop rotating. What happened?**
   *Answer:* Secret Manager Backup & Restore preserves payloads, versions, and labels, **not** IAM policies, rotation settings, `expireTime`/`ttl`, or Pub/Sub notifications (and requires re-selecting CMEK). Re-apply Terraform/IaC policies immediately after restore.
4. **Why does deleting a customer row in BigQuery and Iceberg leave personal data readable for recovery up to `14` days by default, and how does AEAD crypto-shredding eliminate that lag?**
   *Answer:* BigQuery retains deleted rows in Time Travel (`7`d default) followed by Fail-Safe (`7`d fixed = `14`d total), while Iceberg holds old snapshots (`5`d default, skipped if tags/branches exist) and GCS Soft Delete holds removed objects (`7`d default). Encrypting PII with a per-subject KMS-wrapped AEAD keyset lets you destroy only the subject's key row, making all historical ciphertext immediately unreadable.
5. **Under BigQuery On-Demand pricing (`\$6.25 / TiB`), how much is billed when joining `6` lookup tables that each hold `50 KiB` of actual data?**
   *Answer:* Each referenced table hits the `10 MiB` minimum floor: `6 * 10 MiB = 60 MiB` (`62,914,560` bytes) billed instead of `300 KiB` (`204.8x` amplification), costing `(60 / 1,048,576) * 6.25 ≈ \$0.000358` per query—and requiring `maximum_bytes_billed >= 60 MiB` to run without aborting.

## Official Documentation

- [Terraform support for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/terraform-support) · [Authenticate to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/authentication) · [IAM and access control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) · [Lakehouse IAM roles](https://docs.cloud.google.com/lakehouse/docs/iam-roles)
- [About credential vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending) · [Enable credential vending](https://docs.cloud.google.com/lakehouse/docs/enable-credential-vending) · [Manage table ACLs](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl) · [View Lakehouse audit logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs)
- [About managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/about-managed-disaster-recovery) · [Use managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/use-managed-disaster-recovery)
- [Unified Access Policies](https://docs.cloud.google.com/iam/docs/unified-access-policies) · [Compare Agent Identity and Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts) · [Privileged Access Manager](https://docs.cloud.google.com/iam/docs/pam-overview) · [Context-Aware Access for Agents](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security) · [IAP for Agents](https://docs.cloud.google.com/iap/docs/agent-overview)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview) · [Cloud KMS Autokey](https://docs.cloud.google.com/kms/docs/autokey-overview) · [Secret Manager Documentation](https://docs.cloud.google.com/secret-manager/docs) · [Security Command Center](https://docs.cloud.google.com/security-command-center/docs) · [Google SecOps UDM Overview](https://docs.cloud.google.com/chronicle/docs/event-processing/udm-overview) · [Google SecOps BigQuery Export](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export)
- [BigQuery Editions](https://docs.cloud.google.com/bigquery/docs/editions-intro) · [BigQuery Reservations](https://docs.cloud.google.com/bigquery/docs/reservations-intro) · [`JOBS_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs-by-organization) · [Cloud Billing `FOCUS` Export Setup](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-focus-setup) · [`FOCUS` Schema Reference](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export) · [FinOps Hub](https://docs.cloud.google.com/billing/docs/how-to/finops-hub) · [Programmatic Budget Notifications](https://docs.cloud.google.com/billing/docs/how-to/budgets-programmatic-notifications)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
