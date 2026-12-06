# Lesson 02.1 — Organization Hierarchy, Compute-vs.-Storage Split & Multi-Tenancy

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-OPT-IN` · **Writable Region:** `us-central1` · **Break-It Lab:** None (Foundation for `#3` & `#4`)
**Navigation:** [Module 02 Overview](../README.md) · [Lecture 02](../../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) · [ADR 02](../../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) · [Next: Lesson 02.2](../02.2_iam_uap_agent_identity_caa_iap_vending_and_pam/README.md)

> **Math Intuition & Go Deeper:** Connect fixed-capacity amortization and tenant sizing rules to the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## 🧠 Intuition First

Imagine an airport that puts baggage storage, airline ticketing desks, customs screening, and fuel trucks inside one open warehouse with a single door and one shared electric meter. When one airline runs a holiday surge, every other airline stalls in the same doorway, security guards cannot inspect who entered the baggage room, and finance can only guess how to split the power bill.

Google Cloud's **Resource Hierarchy (`Organization -> Folders -> Projects`)** draws the walls, doors, and sub-meters of your Lakehouse before a single table is created. Separating **Storage-Host Projects** from **Domain-Compute Projects** places raw and curated data inside a locked vault while giving each business domain its own metered query engine, quota envelope, and private network corridor.

## Learning Objectives

1. Design a four-tier Google Cloud Lakehouse resource hierarchy (`Organization -> Folders -> Projects -> Datasets / Buckets / Catalogs`) aligned with IAM inheritance, IAM Deny guardrails, and Resource Manager tags.
2. Implement **Compute-vs.-Storage Project Separation** using caller-billed `x-goog-user-project` routing and BigQuery job-project isolation.
3. Architect private zero-external-IP Lakehouse networking across **Shared VPC**, **Private Service Connect (`PSC`)**, and **Secure Web Proxy (`SWP`)**.
4. Choose quantitatively among **Silo**, **Pool**, and **Bridge** multi-tenancy patterns—and recognize why Row-Level Security (`RLS`) belongs strictly within a single organization.
5. Inspect and validate the workshop's opt-in Terraform modules ([`infra/modules/org_hierarchy/main.tf`](../../infra/modules/org_hierarchy/main.tf) and [`infra/modules/spark_network/main.tf`](../../infra/modules/spark_network/main.tf)).

## 1. Organization -> Folders -> Projects & Compute-vs.-Storage Split

```mermaid
flowchart TB
    ORG["Organization Node<br/>(Custom Org Policies · IAM Deny · VPC-SC Access Policy)"]
    F_PLAT["Folder: lakehouse-ws-platform-storage<br/>(Immutable Storage Guardrails · UBLA · PAP Enforced)"]
    F_COMP["Folder: lakehouse-ws-domain-compute<br/>(Slot Reservations · Spark Batches · AI Agents)"]
    F_NET["Folder: lakehouse-ws-network-security<br/>(Shared VPC Host · PSC · SWP · KMS)"]

    P_STOR["Storage Project: acme-storage-prod<br/>GCS HNS + Managed Folders + BQ Storage + Iceberg REST"]
    P_RET["Compute Project: acme-compute-retail<br/>Retail BQ Jobs + Managed Spark + ADK Agents"]
    P_FIN["Compute Project: acme-compute-finance<br/>Finance BQ Jobs + Dedicated Slot Pool"]
    P_HOST["Host Project: acme-network-host<br/>Custom VPC · PGA Subnet · SWP /23 Proxy Subnet"]

    ORG --> F_PLAT
    ORG --> F_COMP
    ORG --> F_NET
    F_PLAT --> P_STOR
    F_COMP --> P_RET
    F_COMP --> P_FIN
    F_NET --> P_HOST
    P_RET -. "Query jobs billed locally (x-goog-user-project)" .-> P_STOR
    P_FIN -. "Isolated slot reservation & quota" .-> P_STOR
    P_HOST -. "Shared VPC subnet attachment" .-> P_RET
```

### How Inheritance & Billing Decoupling Work

| Hierarchy Level | Policies Attached | Inheritance Behavior | Lakehouse Responsibility |
| :--- | :--- | :--- | :--- |
| **Organization** | Baseline Org Policies (`iam.disableServiceAccountKeyCreation`, `compute.skipDefaultNetworkCreation`, `storage.uniformBucketLevelAccess`), root IAM Deny, custom constraints | Enforced on every descendant folder and project unless explicitly overridden (IAM Deny cannot be overridden by Allow). | Platform-wide security floor and compliance posture. |
| **Folders** | `platform-storage`, `domain-compute`, `security-ops`, environment sub-folders (`prod`, `nonprod`) | Cascades IAM, tags, and Org Policies cleanly by lifecycle and trust zone. | Separates storage custodians from domain compute owners; enables `JOBS_BY_FOLDER` chargeback. |
| **Projects** | Billing account link, API enablement, quotas, VPC attachments, BigQuery reservations | Hard quota, billing, and VPC-SC perimeter attachment boundary (`projects/PROJECT_NUMBER`). | Isolates storage (`acme-storage-prod`) from domain compute (`acme-compute-retail`, `acme-compute-finance`). |
| **Resources** | Datasets, tables, GCS buckets, Managed Folders, Iceberg REST catalogs/namespaces/tables | Allow grants inherit from project down to dataset -> table/view/routine (not individual BQML models). | Fine-grained data ownership, `P.C.N.T` catalog ACLs, and column/row policies. |

### Why Split Storage and Compute Projects?

1. **Clean FinOps attribution:** Storage bills accumulate in `acme-storage-prod`; every BigQuery scan, slot-hour, Managed Spark DCU, and Iceberg REST API quota unit bills the calling domain project via `x-goog-user-project`.
2. **Quota and noisy-neighbor isolation:** An unpartitioned query from Marketing cannot exhaust Finance's concurrent interactive query slots or project-level API rate limits.
3. **Zero standing write access for consumers:** Analysts receive `roles/bigquery.jobUser` on *their own* compute project (`acme-compute-retail`) and strictly read-only table roles (`roles/bigquery.dataViewer` or `roles/biglake.viewer` with Credential Vending) on `acme-storage-prod`.

## 2. Private Networking: Shared VPC, PSC & Secure Web Proxy

Production Lakehouse runtimes prohibit public VM IP addresses (`constraints/compute.vmExternalIpAccess`) and delete or skip the default VPC network (`auto_create_subnetworks = false`).

| Component | Layer | Primary Problem Solved | Key Configuration Detail |
| :--- | :---: | :--- | :--- |
| **Shared VPC + PGA** | L3/L4 | Centralizes IPAM, firewalling, Cloud Router, and Cloud NAT in a security-managed Host Project while Managed Spark and Dataflow attach as Service Projects. | Enable `private_ip_google_access = true`; allow intra-subnet `TCP`/`UDP`/`ICMP` (`0-65535`) solely within `subnet_cidr` for Spark shuffle (`infra/modules/spark_network/main.tf`). |
| **Private Service Connect (`PSC`)** | L3/L4 | Reaches Google APIs (`all-apis` or `vpc-sc` bundle) and producer services (AlloyDB, Cloud SQL, Datastream, partner catalogs) through private RFC 1918 IPs in your VPC. | Avoids VPC peering transitivity limits and overlapping CIDR blocks across acquired business units. |
| **Secure Web Proxy (`SWP`)** | L7 TLS | Inspects and restricts outbound HTTPS egress from private Spark/Dataflow/Cloud Run jobs to an explicit FQDN allowlist (e.g., approved package mirrors or SaaS endpoints). | Requires a dedicated regional proxy-only subnet with `purpose = "REGIONAL_MANAGED_PROXY"`, `role = "ACTIVE"`, and prefix length **`/23` or larger** (`512+` IPv4 addresses, e.g., `10.30.16.0/23`). |

## 3. Multi-Tenancy: Silo, Pool & Bridge (+ Operational Sizing Formula)

Choosing the right tenant isolation topology balances regulatory blast radius against idle fixed-capacity cost:

| Dimension | Silo (Dedicated Project/Slot) | Pool (Shared Tables + Logical ACLs) | Bridge (Hybrid Tiered) |
| :--- | :--- | :--- | :--- |
| **Storage Layout** | Dedicated project, GCS bucket, BigQuery dataset, and CMEK key per tenant. | Shared tables partitioned/clustered by `tenant_id` plus `ROW ACCESS POLICY` or Authorized Views. | Dedicated storage projects/buckets for Tier-1 regulated tenants; pooled tables or Managed Folders for long-tail tenants. |
| **Compute Capacity** | Dedicated reservation baseline per tenant (risks stranded idle slots). | Single shared autoscaling reservation maximizing statistical multiplexing. | Dedicated reservation for Tier-1 SLAs; shared autoscaling pool for standard tenants. |
| **Cross-Org Safety** | Safe for mutually untrusted external organizations. | **Internal single-org only!** Never expose shared-table RLS to untrusted external SQL writers (side-channel risk). | Silo/Clean Rooms for external orgs; Pool for internal teams or server-brokered SaaS apps. |
| **IaC / Quota Ceiling** | High Terraform fan-out; slows down beyond a few hundred tenants. | Constant Terraform footprint for `10,000+` tenants. | Scales cleanly to thousands of tenants with bounded project count. |

### Operational Sizing Formula: Fixed Reservation Cost Under Silo vs. Bridge

Suppose a platform serves $N$ total tenants, of whom $N_{\text{tier1}}$ require dedicated Silo reservations of $S_{\min}$ slots (`50`-slot BigQuery Edition increments) while the remaining $N_{\text{pool}} = N - N_{\text{tier1}}$ share a pooled reservation sized by peak concurrency ratio $\rho \in (0, 1]$ at hourly slot rate $r_{\text{slot}}$ over $H = 730$ hours/month:

$$C_{\text{silo}} = N \cdot S_{\min} \cdot r_{\text{slot}} \cdot H, \qquad C_{\text{bridge}} = \left(N_{\text{tier1}} \cdot S_{\min} + \left\lceil \frac{N_{\text{pool}} \cdot S_{\min} \cdot \rho}{50} \right\rceil \cdot 50\right) \cdot r_{\text{slot}} \cdot H$$

```python
import math
import numpy as np

n_total, n_tier1, s_min, rho, rate, hours = 100, 5, 50, 0.12, 0.06, 730
n_pool = n_total - n_tier1
c_silo = n_total * s_min * rate * hours
pool_slots = math.ceil((n_pool * s_min * rho) / 50) * 50
c_bridge = (n_tier1 * s_min + pool_slots) * rate * hours
savings_pct = float(np.round((1.0 - c_bridge / c_silo) * 100.0, 1))
# Silo: \$219,000/mo vs Bridge (5 Silo + 600 pooled slots): \$37,230/mo (83.0% savings)
```

## 4. Alignment with Opt-In Workshop Terraform

Both hierarchy and private network resources live in default-off modules so single-project learners incur `\$0` idle network charges:

- **[`infra/modules/org_hierarchy/main.tf`](../../infra/modules/org_hierarchy/main.tf)** (`enable_org_hierarchy = false`): creates `lakehouse-ws-root`, `lakehouse-ws-platform-storage`, and `lakehouse-ws-domain-compute` folders, optional split `storage_host` / `compute_domain` projects (`auto_create_network = false`), and three CEL custom Organization Policy constraints (`analyticshub.googleapis.com/DataExchange`, `dataplex.googleapis.com/AspectType`, `datalineage.googleapis.com/Process`).
- **[`infra/modules/spark_network/main.tf`](../../infra/modules/spark_network/main.tf)** (`enable_spark_network = false`): provisions a custom-mode regional VPC (`lakehouse-spark-vpc`), Private Google Access subnet (`10.30.0.0/20`), intra-subnet Spark shuffle firewall, Cloud Router + Cloud NAT, and an optional Secure Web Proxy `/23` proxy-only subnet (`10.30.16.0/23`, gated by `enable_secure_web_proxy = false`).

> [!NOTE]
> `LIVE-OPT-IN` Execution Mode: Running `demo.py` or `solution.py` without opt-in organization privileges executes real local Terraform HCL contract validation, CIDR prefix verification, and multi-tenancy cost calculations, and prints an explicit prerequisite notice before any Organization-level mutation.

## 5. Private Service Connect & Shared VPC Operational Checklist

Before promoting a compute project into a production Shared VPC host, verify five network and IAM invariants:

| Check | Requirement | Failure Symptom if Missed |
| :--- | :--- | :--- |
| **PSC API Endpoint Bundle** | Use the `vpc-sc` PSC bundle when inside VPC Service Controls (maps to `restricted.googleapis.com` behavior) or `all-apis` for standard private Google APIs. | Managed Spark or BigQuery client traffic silently exits via Cloud NAT or fails DNS resolution inside locked-down subnets. |
| **Shared VPC Service Project IAM** | Grant the domain's Compute/Dataproc/Dataflow service agents `roles/compute.networkUser` *only* on their assigned subnet—never across the entire Host Project. | Cross-domain workloads can accidentally schedule workers onto another business unit's CIDR block. |
| **SWP Proxy-Only Subnet Sizing** | Reserve an unused RFC 1918 IPv4 block of `/23` (`512` IPs) or larger with `purpose = "REGIONAL_MANAGED_PROXY"` and `role = "ACTIVE"` per region. | Terraform apply fails during Secure Web Proxy gateway creation (`proxy-only subnet too small or missing`). |
| **Spark Intra-Subnet Shuffle Rule** | Restrict ingress `TCP`/`UDP`/`ICMP` (`0-65535`) strictly to `source_ranges = [var.subnet_cidr]`—never `0.0.0.0/0`. | Spark stages either stall on shuffle fetch timeouts (if omitted) or expose executor ports beyond the subnet (if overly broad). |
| **Org Policy Hygiene** | Enforce `iam.disableServiceAccountKeyCreation`, `compute.skipDefaultNetworkCreation`, `compute.vmExternalIpAccess`, and `storage.uniformBucketLevelAccess` at the root folder. | New projects spawn permissive default VPCs or allow legacy per-object GCS ACLs and exported JSON keys. |

### Common Troubleshooting Patterns

- **Cross-project billing lands on the wrong project:** Check that REST calls send `x-goog-user-project: <compute-project-id>` and BigQuery SDK clients initialize `bigquery.Client(project=compute_project_id, location="us-central1")` while referencing fully qualified `` `storage-project.dataset.table` `` identifiers.
- **External partner requests SQL access to a pooled multi-tenant table:** Do **not** add the partner to a BigQuery `ROW ACCESS POLICY`. Route cross-organization SQL consumers through Analytics Hub Data Clean Rooms with `WITH DIFFERENTIAL_PRIVACY` (Lesson `03.4`) or dedicated Silo storage projects to eliminate timing and error-based side channels.
- **Terraform fails creating folders in a personal sandbox:** Folders, custom Org Policy constraints, and VPC-SC access policies require a numeric Google Cloud Organization ID (`organizations/<ORG_ID>`). Leave `enable_org_hierarchy = false` in single-project sandboxes and run the offline contract validators provided in `demo.py` and `solution.py`.

## 6. Key Engineering Takeaways

1. Separate **data custody** (`platform-storage`) from **query execution** (`domain-compute`) so quotas, slot pools, IAM blasts, and bills align naturally with organizational ownership.
2. Standardize on **Bridge multi-tenancy** for growing B2B and enterprise platforms: reserve Silo projects for sovereign/EKM whales while pooling long-tail internal or server-brokered tenants to eliminate `70%–85%` of stranded baseline slot cost.
3. Combine Shared VPC, Private Service Connect, and Secure Web Proxy (`/23` proxy-only subnet) to eliminate public VM IP addresses while preserving auditable L7 FQDN egress control.

## 7. Run the Lesson Artifacts

| File | Purpose | Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](demo.ipynb) | Five-badge interactive notebook with hierarchy validator, SWP CIDR audit, and Bridge vs. Silo cost plots | Open in Colab / BigQuery Studio / Jupyter |
| [`demo.py`](demo.py) | Validates `org_hierarchy` & `spark_network` Terraform contracts and computes Silo vs. Pool vs. Bridge economics | `.venv/bin/python -B demo.py --print-plan` |
| [`demo.sql`](demo.sql) | Storage-host Bridge schema, `GRANT` cross-project compute reader, internal single-org `ROW ACCESS POLICY`, and 4-part `P.C.N.T` read view | `tools/.venv/bin/python -B tools/bq_dry_run.py demo.sql` |
| [`exercise.py`](exercise.py) / [`exercise.sql`](exercise.sql) | Implement `classify_tenant_archetype()` + `validate_swp_proxy_cidr()` and complete the internal tenant RLS filter | `.venv/bin/python -B exercise.py` (raises `NotImplementedError`) |
| [`solution.py`](solution.py) / [`solution.sql`](solution.sql) | Complete verified reference implementation and SQL solution | `.venv/bin/python -B solution.py --print-plan` |

## Official Documentation

| Capability | Reference Link |
| :--- | :--- |
| Lakehouse Terraform Support | [Terraform support for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/terraform-support) |
| Lakehouse IAM & Access Control | [IAM and access control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) |
| BigQuery Row-Level Security | [Introduction to row-level security](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro) |
| BigQuery Authorized Datasets | [Authorized datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets) |
| BigQuery Editions | [Introduction to BigQuery editions](https://docs.cloud.google.com/bigquery/docs/editions-intro) |
| BigQuery Slot Reservations | [Introduction to reservations](https://docs.cloud.google.com/bigquery/docs/reservations-intro) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
