# Lesson 02.2 — IAM, UAP, Agent Identity, CAA, IAP, Credential Vending & PAM

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-CORE` · **Writable Region:** `us-central1` · **Break-It Lab:** **Break-It `#3` (Direct Bucket Backdoor & Breaking IAM Refactor)**
**Navigation:** [Previous: Lesson 02.1](../02.1_org_hierarchy_compute_storage_split_and_multi_tenancy/README.md) · [Module 02 Overview](../README.md) · [Lecture 02](../../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) · [ADR 02](../../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) · [Next: Lesson 02.3](../02.3_vpc_sc_kms_autokey_ekm_secrets_gdpr_and_security_lakehouse/README.md)

> **Math Intuition & Go Deeper:** Connect exposure-window probability and blast-radius reduction to the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Probability and Information](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb), and [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb).

## 🧠 Intuition First

Think of **Credential Vending** like a hotel front desk that issues a single-room keycard expiring at checkout, rather than handing every guest the janitor's master ring to the entire hallway. Even if you lock Room 402 (`gold_payroll`) inside the Iceberg REST catalog, leaving a master key (`roles/storage.objectViewer`) hanging on the bucket hook lets any guest walk straight past the front desk and read the raw Parquet files off Cloud Storage.

AI agents amplify that problem: unlike a human analyst or a deterministic midnight ETL job, an autonomous agent interprets untrusted user prompts and tool outputs. Giving ten AI agents one shared service account with long-lived keys makes it impossible to tell which agent—or which delegating human—read a sensitive table, and lets a stolen bearer token be replayed from outside Google Cloud.

## Learning Objectives

1. Trace Google Cloud's full IAM evaluation cascade across **IAM Allow/Deny**, **Principal Access Boundary (`PAB`)**, **IAM Conditions**, **Resource Manager tags**, and **Unified Access Policies (`UAP`)**.
2. Architect **IAM Agent Identity (`GA`)** with lifecycle-bound SPIFFE IDs, `3LO` Auth Manager secret vaulting, dual audit attribution, **Context-Aware Access (`mTLS` + `RFC 9449 DPoP`)**, and **IAP for Agents**.
3. Configure **Lakehouse Catalog, Namespace & Table ACLs** using `etag` optimistic concurrency alongside **Credential Vending** and **GCS Managed Folders**.
4. Eliminate standing admin privileges with **Privileged Access Manager (`PAM`)** Just-in-Time (`JIT`) entitlements.
5. Reproduce and fix **Break-It `#3`**: close a direct `roles/storage.objectViewer` bucket backdoor while using **Policy Analyzer BigQuery Export** (plus Remote MCP) and **Policy Simulator** to catch a breaking IAM refactor before rollout.

## 1. Zero-Trust Identity & Agent Security Architecture

```mermaid
sequenceDiagram
    participant U as "Human User"
    participant A as "AI Agent (SPIFFE ID + X.509)"
    participant GW as "Agent Gateway + IAP for Agents"
    participant REG as "Agent Registry & IAM/PAB/UAP"
    participant CAT as "Lakehouse Iceberg REST Catalog"
    participant GCS as "Cloud Storage Bucket (Zero User IAM)"

    U->>A: "Prompt (3LO Auth Manager delegated)"
    A->>GW: "Certificate-bound token over mTLS + DPoP proof"
    GW->>REG: "Verify IAP Allow/Deny, PAB ceiling & RFC 9449 DPoP key"
    GW->>CAT: "GET table + x-goog-user-project + X-Iceberg-Access-Delegation: vended-credentials"
    CAT->>CAT: "Evaluate roles/biglake.viewer ACL & dual attribution"
    CAT-->>GW: "Short-lived, prefix-downscoped GCS token"
    GW->>GCS: "Read exact Parquet prefix (no bucket objectViewer role)"
```

### IAM Allow/Deny, PAB & Unified Access Policies (`UAP`)

| Control Layer | Status | Core Capability & Hard Limits | Typical Lakehouse Use |
| :--- | :---: | :--- | :--- |
| **IAM Allow + Conditions** | `GA` | Additive downward grants scoped by CEL (`resource.service`, `resource.type`, `resource.name`, `request.time`, `resource.matchTag()`, IAP `request.auth.access_levels`). | Time-bound analyst read access; tag-driven Bronze/Silver/Gold rules. |
| **IAM Deny Policies** | `GA` | Explicit `DENY` overriding every Allow binding; supports resource-tag functions (`resource.matchTag()` / `matchTagId()`) and `exceptionPrincipals`. | Block `storage.objects.delete` on WORM Bronze buckets for all non-break-glass principals. |
| **Principal Access Boundary (`PAB`)** | `GA` | Caps the exact set of projects/folders/resources a principal (including `iam.googleapis.com/AgentPoolIdentity`) is *eligible* to reach, even if over-granted elsewhere. | Ensure a Retail AI agent can never access Finance projects even after an accidental IAM grant. |
| **Unified Access Policies (`UAP`)** | `Preview` | Consolidates `ALLOW` + `DENY` (up to **`100` rules/policy**) into one decoupled reusable policy with `excludedPrincipals`, `excludedPermissions`, and rule-level conditions (`iap.googleapis.com` GA; `iam.googleapis.com` tags & `eventarc.googleapis.com` Preview). Up to **`5` resources/UAP** and **`5` UAPs/resource**. | Single portable security policy attached uniformly across multiple domain compute folders. |

### IAM Agent Identity (`GA`), CAA (`mTLS` + `DPoP`) & IAP for Agents

1. **IAM Agent Identity vs. Service Accounts:** Deployed AI agents receive a unique, lifecycle-bound **SPIFFE ID** backed by an auto-rotated X.509 certificate—never shared across workloads, never impersonable, and incapable of minting long-lived JSON keys. Traditional service accounts remain the right tool for deterministic batch ETL and CI/CD pipelines.
2. **Brokered `3LO` Delegation & Dual Attribution:** **Agent Identity Auth Manager** (Preview) vaults API keys, 2-legged OAuth, and user-delegated **3-legged OAuth (`3LO`)** tokens outside the model runtime so prompt injections cannot extract raw user tokens. Cloud Audit Logs record the agent's SPIFFE ID for autonomous actions and **dual attribution** (both agent SPIFFE ID and human user) for `3LO` calls.
3. **Context-Aware Access for Agents (`caa-agent-security`):** Enabled by default on Gemini Enterprise Agent Platform, a Google-managed CAA policy enforces **certificate-bound workload access tokens over `mTLS`**. When **Agent Gateway** (Preview) terminates `mTLS`, CAA enforces **Demonstrating Proof of Possession (`DPoP`, RFC 9449)** downstream—confirming that the agent's authorization DPoP proof and the gateway's resource DPoP proof share the same private key inside the agent identity pool. Do not opt out (`GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES` and `GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN` must remain enabled).
4. **IAP for Agents (`agent-overview`):** Agent Gateway uses **Identity-Aware Proxy (`IAP`)** to enforce IAM Allow and Deny policies over **Agent Registry** targets (MCP servers, destination agents, and external endpoints) on both `CLIENT_TO_AGENT` ingress and `AGENT_TO_ANYWHERE` egress.

## 2. GCS Managed Folders, Lakehouse ACLs (`etag`) & Credential Vending

The **Lakehouse runtime catalog** attaches IAM policies independently at three hierarchy scopes—**catalog**, **namespace**, and **table**—with four core roles:

| Lakehouse Role | Scope & Key Capability |
| :--- | :--- |
| `roles/biglake.admin` | Full management of catalogs, namespaces, tables, IAM policies, and `biglake.tables.register` (`register-table`). |
| `roles/biglake.editor` | Create, alter, update, and query tables inside authorized catalogs/namespaces (cannot register arbitrary external metadata locations). |
| `roles/biglake.viewer` | Read table metadata and data via Iceberg REST (receives read-only downscoped GCS tokens when Credential Vending is active). |
| `roles/biglake.metadataViewer` | Inspect catalog, namespace, and table schemas/properties without reading underlying data files. |

Always apply ACL changes with **optimistic concurrency (`etag`)**:

```bash
# 1. Fetch current table policy (includes opaque concurrency etag)
gcloud biglake iceberg tables get-iam-policy gold_orders \
  --catalog="${LAKEHOUSE_CATALOG}" \
  --namespace="${ICEBERG_NAMESPACE}" \
  --project="${PROJECT_ID}" \
  --format=json > table_policy.json

# 2. Edit bindings in table_policy.json while preserving the exact "etag" field, then commit
gcloud biglake iceberg tables set-iam-policy gold_orders table_policy.json \
  --catalog="${LAKEHOUSE_CATALOG}" \
  --namespace="${ICEBERG_NAMESPACE}" \
  --project="${PROJECT_ID}"
```

- **Credential Vending (`X-Iceberg-Access-Delegation: vended-credentials`):** Supported on the **Apache Iceberg REST catalog endpoint only** (not Hive or legacy Custom BigQuery endpoints). Requires Trino `481+` for Trino clients; works natively with Managed Spark, PyIceberg, Flink, and BigQuery. Always send `x-goog-user-project: <caller-project-id>` so API quota and billing hit the caller's compute project.
- **GCS Managed Folders:** For unstructured PDFs, images, or raw landing prefixes outside Iceberg, attach prefix-level IAM using GCS Managed Folders (requires `uniform_bucket_level_access = true`; supported on both flat and Hierarchical Namespace `HNS` buckets).

## 3. PAM JIT, Policy Simulator & Policy Analyzer (+ Exposure Formula)

- **Privileged Access Manager (`PAM`):** Replaces standing `roles/biglake.admin` grants with time-bound entitlements (`infra/modules/org_hierarchy/main.tf` configures `max_request_duration = "3600s"` with manual approval and required justification). Supports agent identities as requesters and programmatic approvers (Preview), plus converting IAM Recommender excess-permission findings into JIT entitlements (Preview).
- **Policy Simulator:** Replays up to `90` days of Cloud Audit Log activity against a candidate IAM policy change *before* applying it, flagging any principal whose active working access would be revoked.
- **Policy Analyzer BigQuery Export & Remote MCP:** Exports organization-wide IAM permission graphs to BigQuery (`iam_policy_analysis`) so platform engineers run SQL audits for toxic or backdoor bindings, and exposes live access-graph queries via Google Cloud's IAM/Policy Analyzer remote MCP server.

### Operational Formula: Standing-Privilege Exposure Reduction (`PAM JIT` + Short-Lived Tokens)

Let $T_{\text{grant}}$ be the active duration of an elevated admin grant over a $30$-day window ($T_{\text{month}} = 720$ hours) for $k$ justified incidents per month, and let $\lambda$ denote the hourly compromise arrival rate during an active privilege window:

$$R_{\text{exposure}} = 1 - \frac{k \cdot T_{\text{grant}}}{T_{\text{month}}}, \qquad P_{\text{hit}} = 1 - e^{-\lambda \cdot k \cdot T_{\text{grant}}}$$

```python
import numpy as np

t_month_hr, k_incidents, t_grant_hr = 720.0, 4, 1.0  # four 1-hour PAM JIT grants/month
reduction_pct = float(np.round((1.0 - (k_incidents * t_grant_hr) / t_month_hr) * 100.0, 2))
# 99.44% reduction in active admin privilege-hours (4 hr vs 720 hr standing roles/biglake.admin)
```

## 4. Break-It `#3`: Direct Bucket Backdoor & Pre-Rollout IAM Safety Check

### The Failure

1. **Backdoor Exposure:** HR restricts `gold_payroll` to `group:hr-comp@acme.example.com` via Iceberg REST table ACLs (`roles/biglake.viewer`), **but** a legacy `roles/storage.objectViewer` binding remains on `gs://<project>-lakehouse-ws` for `group:all-analysts@acme.example.com`. Analysts bypass table IAM completely by downloading raw Parquet objects from GCS.
2. **Naive Fix Outage:** A security engineer blindly deletes *every* `roles/storage.objectViewer` binding on the bucket—including a legacy raw-CSV ingestion service account reading `gs://<project>-lakehouse-ws/raw_unstructured/` that does *not* use Iceberg REST yet—causing a 3:00 AM pipeline outage!

### The Safe Remediation Workflow

1. Query the **Policy Analyzer BigQuery Export** (`demo.sql`) to enumerate every non-service-agent principal holding `storage.objects.get` or `storage.objects.list` on the catalog warehouse bucket.
2. Replay `90` days of Cloud Audit Logs (**Policy Simulator** / log correlation) to split principals into (a) *catalog-only readers* (safe to migrate to Credential Vending and revoke bucket IAM) vs. (b) *active non-catalog raw-prefix readers* (migrate first to a scoped **GCS Managed Folder** `raw_unstructured/` before revoking bucket-wide access).
3. Enable **Credential Vending** on the Iceberg REST catalog and commit the updated table ACL with `etag` validation.

## 5. Agent Registry, Remote MCP Permissions & Troubleshooting

When connecting AI agents to Google-managed remote MCP servers (BigQuery, Knowledge Catalog, Data Lineage, Managed Spark, Cloud Composer, IAM, or Policy Analyzer) through Agent Gateway and **IAP for Agents**, apply three operational rules:

1. **Global Registration for Google-Managed MCP Servers:** Google and Google Cloud remote MCP servers register exclusively in **`global`**—querying or attaching IAP policies in a regional location returns `NOT_FOUND`. Regional Model Armor templates, gateways, and authorization policies must stay co-located in the same region (for example, `us-central1`).
2. **Dual Permission Requirement:** Calling a Google-managed remote MCP tool requires **both** `roles/mcp.toolUser` **and** the underlying data-plane IAM role (for example, `roles/bigquery.dataViewer` or `roles/biglake.viewer`). Agent Registry roles (`roles/agentregistry.viewer`, `user`, `editor`, `admin`) govern catalog discovery only, never runtime invocation.
3. **Credential Access Boundaries:** Where non-Iceberg tooling must read Cloud Storage directly, downscope short-lived tokens with IAM **Credential Access Boundaries** restricted to specific buckets or object prefixes rather than granting standing bucket viewer roles.

### Common Identity & Credential Vending Failure Modes

| Symptom | Root Cause | Production Fix |
| :--- | :--- | :--- |
| `403 PERMISSION_DENIED` on `gcloud storage ls` while Iceberg REST queries succeed | Expected Zero-Trust state when Credential Vending is active and direct bucket grants are removed! | Keep direct bucket grants revoked; query through Iceberg REST (`vended-credentials`) or use Managed Folders for non-Iceberg raw prefixes. |
| `ABORTED` / `etag mismatch` during `set-iam-policy` | Concurrent CI/CD pipeline modified the catalog, namespace, or table ACL between `get-iam-policy` and `set-iam-policy`. | Re-fetch current policy with `get-iam-policy`, re-apply your minimal delta preserving the new `etag`, and retry. |
| `400` / unsupported delegation header on Hive or legacy Custom BigQuery catalog | Credential Vending is supported **only** on the Apache Iceberg REST catalog endpoint (`biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog`). | Migrate engines to the Iceberg REST catalog endpoint (and Trino `481+` for Trino readers). |
| Quarterly finance batch breaks after a clean Policy Simulator check | Policy Simulator replays up to **`90` days** of audit activity; a job running every `95` days had zero observed hits. | Pair Policy Simulator with Policy Analyzer BigQuery Export + code-owner review for quarterly/annual batch jobs. |
| Stolen agent token fails outside Agent Runtime / Agent Gateway | Working as intended: CAA enforces `mTLS` certificate-bound tokens and downstream `RFC 9449 DPoP` key binding. | Never disable `GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES` or `GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN`. |

## 6. Run the Lesson Artifacts

| File | Purpose | Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](demo.ipynb) | Five-badge notebook: live public/regional Credential Vending header probe + Break-It `#3` reproduction & safe fix | Open in Colab / BigQuery Studio / Jupyter |
| [`demo.py`](demo.py) | `LIVE-CORE` probe of Iceberg REST `/v1/config` with `vended-credentials` + backdoor detector, `etag` conflict guard & PAM JIT math | `.venv/bin/python -B demo.py --print-plan` |
| [`demo.sql`](demo.sql) | `GRANT`/`REVOKE`, Policy Analyzer BigQuery export backdoor audit, and `90`-day pre-rollout impact check SQL | `tools/.venv/bin/python -B tools/bq_dry_run.py demo.sql` |
| [`exercise.py`](exercise.py) / [`exercise.sql`](exercise.sql) | Implement `detect_bucket_backdoors()`, `merge_table_acl_with_etag()`, and `classify_iam_refactor_risk()` + fix `REVOKE` audit SQL | `.venv/bin/python -B exercise.py` (raises `NotImplementedError`) |
| [`solution.py`](solution.py) / [`solution.sql`](solution.sql) | Complete verified reference implementation and SQL solution | `.venv/bin/python -B solution.py --print-plan` |

## Official Documentation

| Capability | Reference Link |
| :--- | :--- |
| Lakehouse Authentication | [Authenticate to Lakehouse](https://docs.cloud.google.com/lakehouse/docs/authentication) |
| Lakehouse IAM & Access Control | [IAM and access control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) |
| Lakehouse IAM Roles | [Lakehouse IAM roles and permissions](https://docs.cloud.google.com/lakehouse/docs/iam-roles) |
| Credential Vending Overview | [About credential vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending) |
| Enable Credential Vending | [Enable credential vending](https://docs.cloud.google.com/lakehouse/docs/enable-credential-vending) |
| Manage Table ACLs (`etag`) | [Manage table access control lists](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl) |
| Unified Access Policies | [Unified Access Policies overview](https://docs.cloud.google.com/iam/docs/unified-access-policies) |
| IAM Agent Identity | [Compare Agent Identity and Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts) |
| Context-Aware Access for Agents | [Context-Aware Access for agent security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security) |
| IAP for Agents | [Identity-Aware Proxy for agents](https://docs.cloud.google.com/iap/docs/agent-overview) |
| Privileged Access Manager | [Privileged Access Manager overview](https://docs.cloud.google.com/iam/docs/pam-overview) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
