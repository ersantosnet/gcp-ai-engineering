# Lesson 04.2 — Data Products, Contracts & Governance Workflows

**Foundations & Go Deeper:** Connect versioned data contracts and human-in-the-loop approval gates to production AI lifecycle controls in [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb).

## 🧠 Intuition First

A raw BigQuery dataset is like a commercial warehouse with unlocked shelves: analysts and AI agents wander past half-finished pallets (`tmp_retail_revenue_dump_v2`), expired boxes (`ins_claims_txn`), and restricted crates (`thelook_users_copy`) with no promise of when anything was restocked.

A **Data Product** is the curated retail storefront placed in front of those shelves. Using `dataplex_v1.DataProductServiceClient`, a domain owner bundles up to **`50` related data assets** into one discoverable package, defines up to **`3` audience-scoped access groups** (for example `analysts`, `stewards`, `ai-agents`), attaches explicit **`refresh-cadence`** contracts and a Gemini-ready **`overview`** aspect, and routes metadata or access edits through **Governance Workflows (`ChangeRequest`, `90-day` TTL)** instead of silent in-place overwrites.

```mermaid
flowchart LR
  subgraph DP["DataProduct: retail-margin-analytics (<= 50 Assets, <= 3 Access Groups)"]
    A1["DataAsset: retail_fct_orders_certified"]
    A2["DataAsset: thelook_products_copy"]
    AG1["AccessGroup: analysts (roles/bigquery.dataViewer)"]
    AG2["AccessGroup: ai-agents (roles/bigquery.dataViewer)"]
    AG3["AccessGroup: stewards (roles/bigquery.metadataViewer)"]
    CT["Contracts: refresh-cadence + overview Aspect"]
  end

  PROP["Proposed Edit / Access Request"] --> CR["ChangeRequest (90-day TTL, Preview)"]
  CR --> REV{"Steward Approval"}
  REV -->|"APPROVED"| DP
  REV -->|"REJECTED"| REJ["rejection_comment Logged"]
  REV -->|"Unreviewed > 90d"| EXP["EXPIRED (Auto-Closed)"]
```

## Data Product Anatomy & Hard Limits

`google-cloud-dataplex==2.22.0` ships a native `DataProductServiceClient` supporting `create_data_product`, `create_data_asset`, `list_data_products`, `list_data_assets`, `request_data_product_access`, and corresponding update/delete operations.

| Component | Verified Proto / Limit | Production Guidance |
| :--- | :--- | :--- |
| **`DataProduct`** | `display_name`, `description`, `owner_emails`, `access_groups`, `access_approval_config` | Assign a team distribution group in `owner_emails`, never a single individual's email. |
| **Assets per product** | **`<= 50` `DataAsset` resources** | Split giant multi-domain bundles into cohesive products (for example one product per business KPI group). |
| **Access groups per product** | **`<= 3` `DataProduct.AccessGroup` entries** | Model three durable personas (e.g., `readers`, `ai-consumers`, `stewards`) backed by `google_group` or `service_account` principals. |
| **`DataAsset.access_group_configs`** | Maps each access-group ID to `iam_roles` (for example `roles/bigquery.dataViewer`) | Grant least-privilege read roles; never attach `roles/bigquery.admin` to a consumer access group. |
| **Contracts (`refresh-cadence`)** | System/contract aspect recording freshness cadence & SLA window | Pair with Module 03.2 `FRESHNESS` Auto DQ rules so contract promises are continuously verified. |
| **Gemini `overview` aspect** | `dataplex-types.global.overview` (`content` Markdown) | Write concise scope, excluded trap tables, join keys, and canonical KPI formulas read directly by `lookup_context`. |

### Constructing a `DataProduct` & `DataAsset` in Python

```python
from google.cloud import dataplex_v1

product = dataplex_v1.DataProduct(
    display_name="Retail Net Realized Margin Product",
    description="Certified retail orders and product dimensions for executive & AI KPI queries.",
    owner_emails=["retail-data-stewards@example.com"],
    labels={"workshop": "kc-ai", "domain": "retail-commerce", "tier": "gold"},
    access_groups={
        "analysts": dataplex_v1.DataProduct.AccessGroup(
            id="analysts",
            display_name="BI & Financial Analysts",
            description="Read-only SQL access to certified retail margin assets.",
            principal=dataplex_v1.DataProduct.Principal(
                google_group="retail-analysts@example.com"
            ),
        ),
        "ai-agents": dataplex_v1.DataProduct.AccessGroup(
            id="ai-agents",
            display_name="Conversational Analytics Agents",
            description="Service account bound to Layer 1 Metadata Gate & read-only queries.",
            principal=dataplex_v1.DataProduct.Principal(
                service_account="kc-ai-agent@your-gcp-project-id.iam.gserviceaccount.com"
            ),
        ),
    },
)
```

Notice also that Knowledge Catalog exposes **11 hosted remote MCP tools** under `https://dataplex.googleapis.com/mcp/data-products` (`create_data_product`, `list_data_products`, `create_data_asset`, `list_data_assets`, and related CRUD operations — verified in `kc_ai_lab.catalog_ops.HOSTED_MCP_ENDPOINTS` and used interactively in Module 08).

## Data Contracts: `refresh-cadence` & Gemini `overview`

Two aspects turn a bundle of tables into an AI-consumable contract:

1. **`refresh-cadence` contract:** Declares how often consumers and agents should expect fresh rows (for example `DAILY`, SLA cutoff `06:00 UTC`, grace window `2 hours`). When a table's latest partition exceeds the cadence window, `ins_claims_txn`'s Auto DQ rule trips and stops agents from quoting stale totals.
2. **Gemini `overview` aspect (`dataplex-types.global.overview`):** Rich Markdown attached to the product or entry stating **intended use**, **explicit non-uses** (for example "do not query `tmp_retail_revenue_dump_v2`"), **grain**, and **canonical metric formula**. Keep it concise because every extra paragraph consumes `lookup_context` character budget.

### Operational Approval-Queue Capacity Formula

If a domain receives $\lambda$ metadata change requests per week and stewards review $\mu$ requests per week, a pending queue explodes whenever $\lambda \ge \mu$. With the **`90-day` (`~12.86`-week) `ChangeRequest` TTL**, any request waiting longer than 90 days auto-transitions to `EXPIRED`:

$$W_{\text{days}} \approx \frac{Q_{\text{pending}}}{\mu / 7} \le 90$$

Check queue health in Python before enabling batch enrichment change requests:

```python
def will_expire_before_review(pending_count: int, weekly_reviews: float, ttl_days: int = 90) -> bool:
    return weekly_reviews <= 0 or (pending_count / (weekly_reviews / 7.0)) > ttl_days
```

## Governance Workflows (`ChangeRequest` & REST v1 Fallback)

In `google-cloud-dataplex==2.22.0`, inspect the exact SDK boundary:

- `dataplex_v1.ChangeRequest` **is present** (`ChangeType` covers `CREATE_ENTRY`, `UPDATE_ENTRY`, `DELETE_ENTRY`, glossary edits, entry-link edits, and `REQUEST_DATA_PRODUCT_ACCESS`; `State` covers `NEW`, `APPROVED`, `REJECTED`, `EXPIRED`, `REVOKED`).
- `dataplex_v1.ApprovalWorkflowServiceClient` is **absent** from `2.22.0`.
- For programmatic metadata `changeRequests` submission, validate the `ChangeRequest` payload structure locally and invoke `kc_ai_lab.catalog_ops.build_change_request_rest_request` + `invoke_dataplex_rest_v1` targeting `https://dataplex.googleapis.com/v1/projects/{project}/locations/{location}/changeRequests`.

```python
from kc_ai_lab.catalog_ops import build_bigquery_entry_name, build_change_request_rest_request

entry_name = build_bigquery_entry_name(
    "your-gcp-project-id", "US", "kc_ai_workshop", "retail_fct_orders_certified"
)
cr_req = build_change_request_rest_request(
    project_id="your-gcp-project-id",
    location="us-central1",
    entry_name=entry_name,
    summary="Update Net Realized Margin overview with refresh-cadence SLA (06:00 UTC daily).",
    proposed_overview="Certified GOLD retail orders. Exclude Cancelled & Returned statuses.",
)
```

> [!WARNING]
> **Preview Compliance Boundary (Governance Workflows):**
> Governance Workflows (`changeRequests`) are a **Preview** feature and do **not** currently support **CMEK** or **VPC Service Controls (VPC-SC)**, and unreviewed requests expire after a **`90-day` TTL**. Never put customer PII, credentials, or regulated secrets inside `justification`, `summary`, or `proposedAspectData`. (By contrast, check [VPC Service Controls for data products](https://docs.cloud.google.com/knowledge-catalog/docs/vpcsc-data-products) for Data Product perimeter coverage.)

## Step-by-Step Walkthrough

```bash
# Offline plan & validation: checks <=50 assets, <=3 access groups, ChangeRequest proto & REST v1
uv run python 04_data_domains_products_and_event_governance/04.2_data_products_contracts_and_governance_workflows/demo.py --print-plan
uv run python 04_data_domains_products_and_event_governance/04.2_data_products_contracts_and_governance_workflows/demo.py --dry-run

# Live run: lists DataProducts and validates a temporary product lifecycle (cleans up in finally:)
uv run python 04_data_domains_products_and_event_governance/04.2_data_products_contracts_and_governance_workflows/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 04_data_domains_products_and_event_governance/04.2_data_products_contracts_and_governance_workflows/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Adding a 4th access group or 51st asset to a `DataProduct`:** Violating the **`<= 3` access groups** or **`<= 50` assets** hard cap rejects deployment mid-rollout. **Guardrail:** Validate both bounds locally before calling `create_data_product` / `create_data_asset`.
- **Break-It 2 — Packaging trap or restricted PII tables inside a general-audience Data Product:** Adding `tmp_retail_revenue_dump_v2` or `thelook_users_copy` to `retail-margin-analytics` grants every member of `analysts` and `ai-agents` access to uncertified or restricted data. **Guardrail:** Cross-check candidate assets against `CERTIFIED_TABLES` and reject `TRAP_TABLES` / `RESTRICTED_TABLES` in CI.
- **Break-It 3 — Letting `ChangeRequest` items silently hit the `90-day` TTL:** Orphaned metadata updates submitted right before a reorganization vanish into `EXPIRED` state without notifying the requester. **Guardrail:** Monitor pending `NEW` requests older than 30 days and assign group owners rather than individuals.
- **Break-It 4 — Putting Governance Workflows inside a strict VPC-SC / CMEK project:** Preview Governance Workflows do not support CMEK or VPC-SC. **Guardrail:** Verify regulated workload compliance posture before enabling automated `changeRequests` in restricted perimeters; use GitOps PR approvals for metadata-as-code when strict VPC-SC + CMEK is mandatory.
- **Break-It 5 — Deleting a `DataProduct` before removing its child `DataAsset` resources:** Deleting a non-empty product fails unless child assets are removed first. **Guardrail:** Delete all temporary `DataAsset` resources before calling `delete_data_product` inside `finally:`.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook building a `DataProduct`, child `DataAsset`s, contracts, and REST v1 `ChangeRequest` | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first CLI validating product caps (`<= 50` assets, `<= 3` access groups) and workflow payloads | `uv run python demo.py --dry-run` (pass `--submit-change-request` live for Preview `validateOnly=true`) |
| `exercise.py` | Learner stubs: `validate_data_product_bundle` and `evaluate_workflow_eligibility` | Enforce product caps, allowed cadences, `90-day` TTL, and CMEK/VPC-SC routing |
| `solution.py` | Reference validator verifying clean bundles, multi-violation rejection, and GitOps routing | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and reports:

- `sdk_has_data_product_client: true`, `sdk_has_change_request_proto: true`, `sdk_has_approval_workflow_client: false`.
- `access_group_count: 3` (`max_access_groups: 3`) and `asset_count: 2` (`max_assets: 50`: `retail-fct-orders-certified`, `thelook-products-copy`).
- `change_request_type: "UPDATE_ENTRY"`, `change_request_ttl_days: 90`, and `governance_workflows_preview_compliance: {"cmek": false, "vpc_sc": false}`.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Data products overview & limits | [Data products overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) |
| Creating data products & assets | [Create data products](https://docs.cloud.google.com/knowledge-catalog/docs/create-data-products) |
| Managing contracts & access groups | [Manage data products](https://docs.cloud.google.com/knowledge-catalog/docs/manage-data-products) |
| Discovering & requesting access | [Use data products](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-products) |
| Governance workflows overview (`90-day` TTL) | [About governance workflows](https://docs.cloud.google.com/knowledge-catalog/docs/about-governance-workflows) |
| Metadata change workflows | [Metadata change workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows) |
| Approving & managing requests | [Manage requests](https://docs.cloud.google.com/knowledge-catalog/docs/manage-requests) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
