# Lecture 04 — Data Domains, Data Products, `metadataFeeds` & Sovereignty

**Module:** [04 — Data Domains, Products & Event Governance](../04_data_domains_products_and_event_governance/README.md) · **Companion Labs:** `04.1`–`04.4` · **ADR:** [ADR-04](../architectures/04_adr_domains_products_and_feeds.md) · **Cheatsheet:** [04 — Domains, Products, Feeds & Compliance](../cheatsheets/04_domains_products_feeds_and_compliance.md) · **Estimated Study Time:** 65 minutes

Modules `01` through `03` operate at the granularity of individual tables, columns, glossary terms, quality scans, and lineage edges. That granularity handles a 16-table workshop mesh cleanly, yet breaks down when an enterprise scales to 40 business units, 15,000 BigQuery datasets, and hundreds of autonomous AI agents sharing cached context. This chapter constructs Knowledge Catalog's **organizational, contractual, event-driven, and sovereign enforcement plane**: logical **Data Domains** (explicitly separated from legacy Dataplex Lake **Zones**), governed **Data Products** with human-in-the-loop **`changeRequests`**, reactive **signature-only `metadataFeeds`** over Pub/Sub, and database-enforced **BigQuery `DataPolicy` dynamic masking**, **row-access policies**, **VPC-SC**, and **CMEK** boundaries.

## Learning Objectives

After studying this chapter and completing Lessons `04.1` through `04.4`, you will be able to:

1. Architect federated **Data Domain** hierarchies obeying all documented bounds (`5` nesting levels, `50` direct subdomains, `1,000`/region, `500` resources) via the REST v1 fallback (since `DataDomainServiceClient` is absent from `google-cloud-dataplex==2.22.0`), while avoiding the anti-pattern of conflating Data Domains with legacy Dataplex Lake **`Zones` (`Raw` / `Curated`)**.
2. Package consumer-ready **Data Products** using native `DataProductServiceClient` (`<= 50` assets, `<= 3` group-owned access groups, `refresh-cadence` and `overview` contracts) and route metadata edits through Governance Workflow **`changeRequests`** (`90-day` TTL, REST v1 fallback).
3. Build event-driven context-cache invalidation consumers over **`metadataFeeds`** and Cloud Pub/Sub (`kc-ai-metadata-feeds`), handling the `10-minute` activation lag, at-least-once delivery, idempotent deduplication, and **signature-only** hydration via `lookup_entry`.
4. Enforce sovereign data access using **BigQuery `DataPolicy` dynamic masking** (on exempt policy tags), **row-access policies** (`CREATE ROW ACCESS POLICY`), **VPC-SC**, and **CMEK**, while transparently accounting for Preview compliance limits.

## First-Principles Mental Model

Centralized data governance teams inevitably become bottlenecks once an organization crosses a handful of analytics domains. Either every metadata edit waits three weeks in a single Jira queue (causing stewards to abandon the catalog), or platform teams grant unrestricted admin access everywhere (causing metric drift, orphan tables, and accidental PII exposure).

**Federated computational governance** resolves that tension through four orthogonal boundaries:

1. **Accountability Boundary (Data Domains):** Groups logical assets by *business ownership* (`retail`, `fintech`, `insurance`, `healthcare-ops`) across GCP projects without physically copying data.
2. **Consumption Boundary (Data Products & Governance Workflows):** Bundles certified assets behind a versioned contract (`<= 50` assets, `<= 3` access groups, `refresh-cadence` SLA) with auditable approval gates (`changeRequests`, `90-day` TTL) before metadata changes go live.
3. **Freshness Propagation Boundary (`metadataFeeds`):** Replaces wasteful catalog polling with push-based, signature-only Pub/Sub notifications that trigger instant, IAM-respecting LLM context-cache invalidation.
4. **Hard Enforcement Boundary (BigQuery FGAC + Perimeters):** Keeps authorization inside the database engine (dynamic masking, row-access policies) and network/crypto perimeter (VPC-SC, CMEK), so even a compromised or buggy agent prompt can never read forbidden bytes.

```mermaid
flowchart TB
    subgraph Org["1. Logical Ownership (REST v1 Preview)"]
        ROOT["Enterprise Domain (Level 1)"] --> RET["retail-commerce (Level 2)"]
        ROOT --> FIN["fintech-lending (Level 2)"]
        ROOT --> INS["insurance-claims (Level 2)"]
        ROOT --> HC["healthcare-ops (Level 2)"]
    end

    subgraph Prod["2. Contractual Packaging & HITL Approvals"]
        DP["DataProduct (<= 50 Assets, <= 3 Access Groups, refresh-cadence)"]
        CR["Governance Workflow changeRequests (90-day TTL, REST v1)"]
        CR -->|"Approve"| DP
    end

    subgraph Events["3. Reactive Event Mesh (10-min Activation Lag)"]
        MF["metadataFeeds (CatalogServiceClient)"] -->|"At-least-once signature-only"| PS["Pub/Sub (kc-ai-metadata-feeds)"]
        PS --> HYD["Consumer: Dedupe + lookup_entry Hydration"]
        HYD --> INV["Invalidate Stale LLM / ADK Context Cache"]
    end

    subgraph Sec["4. Hard Sovereignty Boundary"]
        MASK["BigQuery DataPolicy Masking (Exempt Policy Tags)"]
        RLS["Row-Access Policies (CREATE ROW ACCESS POLICY)"]
        PER["VPC-SC Perimeters & CMEK"]
    end

    RET --> DP
    DP --> MF
    DP --> MASK & RLS & PER
```

## Data Domains vs. Legacy Dataplex Lake `Zones`

Teams migrating from classic Dataplex Lakes frequently make one costly modeling error: they recreate `raw` and `curated` folders as top-level **Data Domains**. That mistake copies a *storage-stage* taxonomy into an *organizational-ownership* construct, forcing Retail, FinTech, Insurance, and Healthcare engineers to fight over the same `curated` domain IAM policy.

### Side-by-Side Comparison

| Dimension | Knowledge Catalog **Data Domains** (Preview) | Legacy Dataplex Lake **`Zones` (`Raw` / `Curated`)** |
| :--- | :--- | :--- |
| **Core Organizing Axis** | **Business ownership & functional domain** (`retail`, `fintech`, `insurance`, `healthcare-ops`) | **Physical ingestion / storage lifecycle stage** (`Raw` vs. `Curated` buckets & datasets) |
| **Parent Hierarchy** | Multi-level tree (`DataDomain` -> nested subdomains, up to `5` levels) | Flat two-step tree (`Lake` -> `Zone` -> `Asset`) |
| **Data Movement** | **Zero-copy logical bindings** (`dataDomains.bindings`) across projects/engines | Attaches Cloud Storage buckets & BigQuery datasets as physical lake assets |
| **Stewardship & IAM** | Delegates governance, glossaries, Data Products, and approval workflows to domain owners | Historically coupled storage discovery, Spark environments, and security sync |
| **How to Represent Medallion Tiers** | Use typed `official-data-product-spec.tier` (`GOLD` / `SILVER` / `BRONZE_ADHOC`) aspects! | Hardcoded `RAW` and `CURATED` zone types |
| **SDK Status (`2.22.0`)** | **`DataDomainServiceClient` absent** — use REST v1 (`projects.locations.dataDomains`) | Legacy `DataplexServiceClient` lake/zone RPCs |

Keep the rule crisp: **Domains answer *who owns it*; Aspects (`tier=GOLD`) answer *how refined it is*.** Never name a Data Domain `raw-zone` or `bronze-staging`.

### Documented Data Domain Quotas & Hierarchy Example

Every Data Domain design must stay strictly within four documented capacity limits:

| Limit | Verified Bound | Architectural Planning Rule |
| :--- | :---: | :--- |
| **Maximum nesting depth** | **`5` levels** | Keep most enterprises to `2–3` levels (Enterprise -> Line of Business -> Subdomain) to avoid brittle reorgs. |
| **Direct subdomains per parent** | **`50`** subdomains | Split oversized parents once a division exceeds ~25 subdomains to leave headroom. |
| **Total domains per region** | **`1,000`** domains / region | Centralize taxonomy naming standards (AIP-122 lowercase hyphens) via Terraform/CI. |
| **Bound resources per domain** | **`500`** resources / domain | Bind at the dataset or Data Product granularity rather than binding thousands of scratch tables individually. |

For our 4-vertical `kc_ai_workshop` estate, a clean 3-level hierarchy fits comfortably inside every quota:

```text
enterprise-root (Level 1)
├── retail-commerce (Level 2)
│   ├── retail-orders-margin (Level 3)     -> retail_fct_orders_certified, thelook_products_copy
│   └── retail-customer-ops (Level 3)      -> thelook_users_copy (RESTRICTED_PII)
├── fintech-lending (Level 2)
│   ├── credit-risk (Level 3)              -> fintech_loan_ledger, fintech_merchant_risk
│   └── retail-banking-pii (Level 3)       -> fintech_acct_balances, kc_banking_customers_pii
├── insurance-claims (Level 2)             -> ins_policy_master, ins_claims_txn
└── healthcare-ops (Level 2)               -> hc_provider_dim, hc_encounters, hc_readmission_flags
```

### REST v1 Fallback for Data Domains (`google-cloud-dataplex==2.22.0`)

Because `DataDomainServiceClient` is **absent** from `google-cloud-dataplex==2.22.0`, [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py#L224-L247) builds validated REST v1 requests targeting `https://dataplex.googleapis.com/v1/projects/{project}/locations/{location}/dataDomains` (and `.../dataDomains/{domain}/bindings` to associate entries/datasets):

```python
from kc_ai_lab.catalog_ops import (
    build_data_domain_rest_request,
    invoke_dataplex_rest_v1,
)
from kc_ai_lab.config import load_config

cfg = load_config()

# Level 1 parent domain in us-central1 (Preview REST v1).
root_req = build_data_domain_rest_request(
    project_id=cfg.project_id,
    location=cfg.resource_region,
    domain_id="enterprise-root",
    display_name="Enterprise Analytics Root",
    description="Top-level logical ownership root spanning four business verticals.",
)

# Level 2 child domain referencing parentDomain resource path.
retail_req = build_data_domain_rest_request(
    project_id=cfg.project_id,
    location=cfg.resource_region,
    domain_id="retail-commerce",
    display_name="Retail & E-Commerce",
    description="Owns certified retail orders, product dimensions, and margin KPIs.",
    parent_domain=(
        f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
        "/dataDomains/enterprise-root"
    ),
)

# Execute live against Dataplex REST v1 using caller ADC when pre-flight passes:
# invoke_dataplex_rest_v1(root_req, cfg)
# invoke_dataplex_rest_v1(retail_req, cfg)
```

Before submitting a domain tree in CI, validate depth `<= 5`, direct child count `<= 50`, regional total `<= 1,000`, bound resources `<= 500`, and AIP-122 ID format (`^[a-z][a-z0-9-]{0,62}$`) — and reject any domain ID containing legacy storage-zone names (`raw`, `curated`, `bronze`, `tmp`) unless explicitly exempted by an architect.

## Data Products, Contracts & Governance Workflows

A Data Domain answers *who owns a portfolio of assets*; a **Data Product** answers *what exact, certified package consumers and AI agents are allowed to use, under what SLA, and with what access group*. Unlike a raw BigQuery dataset that often mixes certified facts (`retail_fct_orders_certified`), staging dumps (`tmp_retail_revenue_dump_v2`), and restricted PII (`thelook_users_copy`), a Data Product exposes **only the curated consumer interface**.

### `DataProduct` & `DataAsset` Contracts (`DataProductServiceClient`)

`dataplex_v1.DataProductServiceClient` is **natively available** in `google-cloud-dataplex==2.22.0` (and is also surfaced over the Hosted Remote MCP endpoint `https://dataplex.googleapis.com/mcp/data-products` explored in [Lecture 08](08_adk_agents_hosted_mcp_and_safety.md)). Respect three design invariants on every Data Product:

1. **Asset Cap (`<= 50` `DataAsset`s per product):** Prevents turning a Data Product into a bloated replica of an entire warehouse. If a product needs 80 tables, split it into cohesive bounded contexts (for example *Retail Margin Core* vs. *Retail Fulfillment Logistics*).
2. **Access Group Cap (`<= 3` `AccessGroup`s per product):** Forces clean, role-based access tiers rather than per-user IAM sprawl. Standard pattern across `kc_ai_workshop`:
   - `analysts` — Google Group (`retail-analysts@example.com`) with read-only analytical roles.
   - `ai-agents` — Dedicated service account (`kc-ai-agent@<project>.iam.gserviceaccount.com`) running Layer 1–3 gated NL2SQL queries.
   - `stewards` — Google Group (`retail-data-stewards@example.com`) for metadata attestation and Auto DQ review.
3. **Group Ownership & Explicit Contract Aspects:** Populate `owner_emails` with durable team/group addresses rather than personal employee emails (preventing orphaned ownership when someone changes roles), and attach contract aspects including **`refresh-cadence`** (documenting expected update frequency and SLA) and `dataplex-types.global.overview` (consumer onboarding guide, canonical KPIs, and explicit exclusions).

```python
from google.cloud import dataplex_v1

from kc_ai_lab.config import load_config

cfg = load_config()
client = dataplex_v1.DataProductServiceClient()
parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"

MAX_ASSETS_PER_PRODUCT = 50
MAX_ACCESS_GROUPS = 3

access_groups = {
    "analysts": dataplex_v1.DataProduct.AccessGroup(
        id="analysts",
        display_name="BI & Financial Analysts",
        description="Read-only access to certified retail margin assets.",
        principal=dataplex_v1.DataProduct.Principal(
            google_group="retail-analysts@example.com"
        ),
    ),
    "ai-agents": dataplex_v1.DataProduct.AccessGroup(
        id="ai-agents",
        display_name="Conversational Analytics Agents",
        description="Least-privilege service account for gated NL2SQL agents.",
        principal=dataplex_v1.DataProduct.Principal(
            service_account=f"kc-ai-agent@{cfg.project_id}.iam.gserviceaccount.com"
        ),
    ),
    "stewards": dataplex_v1.DataProduct.AccessGroup(
        id="stewards",
        display_name="Retail Data Stewards",
        description="Metadata curation, change-request review, and DQ ownership.",
        principal=dataplex_v1.DataProduct.Principal(
            google_group="retail-data-stewards@example.com"
        ),
    ),
}
assert len(access_groups) <= MAX_ACCESS_GROUPS

product = dataplex_v1.DataProduct(
    display_name="Retail Net Realized Margin Product",
    description=(
        "GOLD certified retail orders and product dimensions for Net Realized Margin "
        "(excludes Cancelled/Returned statuses, tmp_retail_revenue_dump_v2, and PII)."
    ),
    owner_emails=["retail-data-stewards@example.com"],
    labels={"workshop": "kc-ai", "domain": "retail-commerce", "refresh-cadence": "daily"},
    access_groups=access_groups,
)

op = client.create_data_product(
    parent=parent,
    data_product_id="retail-net-realized-margin",
    data_product=product,
)
created = op.result(timeout=180)

# Attach ONLY certified non-PII tables (never tmp_retail_revenue_dump_v2 or thelook_users_copy).
certified_tables = ("retail_fct_orders_certified", "thelook_products_copy")
assert len(certified_tables) <= MAX_ASSETS_PER_PRODUCT
for table in certified_tables:
    asset = dataplex_v1.DataAsset(
        resource=(
            f"//bigquery.googleapis.com/projects/{cfg.project_id}"
            f"/datasets/{cfg.bq_dataset}/tables/{table}"
        ),
        access_group_configs={
            "analysts": dataplex_v1.DataAsset.AccessGroupConfig(
                iam_roles=["roles/bigquery.dataViewer"]
            ),
            "ai-agents": dataplex_v1.DataAsset.AccessGroupConfig(
                iam_roles=["roles/bigquery.dataViewer"]
            ),
        },
    )
    client.create_data_asset(
        parent=created.name,
        data_asset_id=table.replace("_", "-"),
        data_asset=asset,
    ).result(timeout=120)
```

Notice how `DataAsset.access_group_configs` maps each abstract product group (`analysts`, `ai-agents`) onto concrete IAM roles (`roles/bigquery.dataViewer`) on the underlying BigQuery tables. Consumers discover the product in Knowledge Catalog, inspect its `refresh-cadence` contract and Auto DQ scorecard, and submit self-service access requests via `projects.locations.dataProducts:requestAccess` instead of filing ad-hoc IAM tickets.

### Governance Workflow `changeRequests` (`90-Day` TTL, Preview)

When an AI enrichment agent (or junior analyst) proposes changing the `overview` description or certification tier of a `GOLD` table like `fintech_loan_ledger`, direct `update_entry` writes bypass peer review. **Governance Workflows** introduce an auditable, human-in-the-loop **`ChangeRequest`** lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING : "Submit POST /v1/.../changeRequests"
    PENDING --> APPROVED : "Steward calls :approve (mutates target Entry)"
    PENDING --> REJECTED : "Steward calls :reject (preserves Entry)"
    PENDING --> EXPIRED : "90-day TTL elapsed without decision"
    APPROVED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

Notice the subtle SDK split in `google-cloud-dataplex==2.22.0`: the **`dataplex_v1.ChangeRequest`** protobuf message *is* present, whereas **`ApprovalWorkflowServiceClient` is absent**. Validate payloads locally and submit via [`kc_ai_lab.catalog_ops.build_change_request_rest_request()`](../kc_ai_lab/catalog_ops.py#L250-L272):

```python
from kc_ai_lab.catalog_ops import (
    build_bigquery_entry_name,
    build_change_request_rest_request,
    invoke_dataplex_rest_v1,
)
from kc_ai_lab.config import load_config

cfg = load_config()
loan_entry = build_bigquery_entry_name(
    cfg.project_id, cfg.bq_location, cfg.bq_dataset, "fintech_loan_ledger"
)

cr_req = build_change_request_rest_request(
    project_id=cfg.project_id,
    location=cfg.resource_region,
    entry_name=loan_entry,
    summary="Document int_accr_bp basis-point division (/ 10000.0) and B4 default definition.",
    proposed_overview=(
        "GOLD commercial and consumer loan ledger. Divide int_accr_bp by 10000.0 "
        "for decimal coupon rate. Regulatory Default = (dpd_bkt_cd = 'B4' OR woff_flg = 1)."
    ),
)
# Pending changeRequests expire automatically after 90 days (CHANGE_REQUEST_TTL_DAYS = 90).
# invoke_dataplex_rest_v1(cr_req, cfg)
```

Track pending request age in steward dashboards: any `ChangeRequest` left untouched past its **`90-day` TTL** expires automatically, so configure Slack/ticket escalation reminders at day `7` and day `30` to prevent silent review loss.

## Event-Driven Governance with `metadataFeeds`

Conversational agents cache compiled YAML `lookup_context` blocks and Data Agent routing indices to keep P50 latency low and cut API quota usage. Without push notifications, how does a running agent learn that a steward just flipped `kc-data-sensitivity.classification` to `RESTRICTED_PII`, revoked `is_certified`, or failed an Auto DQ scan?

Polling `lookup_entry` across 5,000 tables every minute burns `300,000` RPCs/hour and still leaves a stale window. **`metadataFeeds`** (`CatalogServiceClient.create_metadata_feed`, native in `google-cloud-dataplex==2.22.0`) solves this reactively by streaming catalog change notifications to a **Cloud Pub/Sub** topic (in our workshop: `kc-ai-metadata-feeds`, provisioned by `infra/main.tf`).

### Three Mandatory Behavioral Guarantees

Design every `metadataFeeds` consumer around three non-negotiable platform behaviors:

1. **`10-Minute` Activation Lag:** After creating a `MetadataFeed` or modifying its filters/scope, allow up to **`10` minutes** before expecting change events to arrive in Pub/Sub. Never assert immediate sub-second delivery right after `terraform apply` or `create_metadata_feed`.
2. **At-Least-Once Delivery (Duplicates & Out-of-Order Events):** Pub/Sub and `metadataFeeds` guarantee *at-least-once* delivery, not *exactly-once* ordering. Consumers **must** deduplicate idempotently using `(entry_name, event_id)` or entry update timestamps (`entry.update_time`) so a delayed older event cannot overwrite fresher cached state.
3. **Signature-Only Payloads (Hydrate via `lookup_entry`):** Pub/Sub messages intentionally contain **only event signatures** — which entry changed, the change type (`CREATE`, `UPDATE`, `DELETE`), changed aspect keys, and timestamp — **not** the full entry body or aspect field values! Why? Two reasons: (a) keeping messages tiny avoids Pub/Sub size limits on wide schemas, and (b) omitting field contents prevents unauthorized Pub/Sub subscribers from reading restricted metadata. Your consumer must call **`CatalogServiceClient.lookup_entry`** (evaluated under the consumer's own IAM identity!) to hydrate the authoritative current state.

```mermaid
sequenceDiagram
    participant Steward as "Steward / Auto DQ Scan"
    participant KC as "Knowledge Catalog API"
    participant Feed as "metadataFeed (<= 10m activation)"
    participant PS as "Pub/Sub (kc-ai-metadata-feeds)"
    participant Worker as "Idempotent Cache Worker"
    participant Cache as "LLM Context Cache"

    Steward->>KC: "update_entry (classification=RESTRICTED_PII)"
    KC--)Feed: "Match scope + aspect filter"
    Feed->>PS: "Publish SIGNATURE-ONLY message (at-least-once)"
    PS->>Worker: "Deliver message (entry_name, change_type, changed_aspects)"
    Worker->>Worker: "Check dedupe key (message_id / update_time)"
    alt "Already processed or stale timestamp"
        Worker-->>PS: "ACK (no-op)"
    else "New mutation"
        Worker->>KC: "lookup_entry(name, entry_name, view=FULL)"
        KC-->>Worker: "Authoritative Entry (or 404 if deleted)"
        Worker->>Cache: "Evict / quarantine cached YAML context"
        Worker-->>PS: "ACK"
    end
```

### Creating a `MetadataFeed` & Writing an Idempotent Hydration Worker

Ensure the Google-managed Dataplex service agent holds `roles/pubsub.publisher` on `projects/{project}/topics/kc-ai-metadata-feeds` before calling `create_metadata_feed`:

```python
from datetime import datetime
from typing import Any

from google.cloud import dataplex_v1

from kc_ai_lab.catalog_ops import get_catalog_client
from kc_ai_lab.config import load_config

cfg = load_config()
client = get_catalog_client(cfg)

# 1. Provision scoped MetadataFeed filtering strictly on governance-relevant aspects.
feed = dataplex_v1.MetadataFeed(
    scope=dataplex_v1.MetadataFeed.Scope(
        organization_level=False,
        projects=[f"projects/{cfg.project_id}"],
    ),
    filters=dataplex_v1.MetadataFeed.Filters(
        aspect_types=[
            f"projects/{cfg.project_id}/locations/global/aspectTypes/kc-data-sensitivity",
            f"projects/{cfg.project_id}/locations/global/aspectTypes/official-data-product-spec",
            f"projects/{cfg.project_id}/locations/global/aspectTypes/kc-ai-readiness",
            "projects/dataplex-types/locations/global/aspectTypes/data-quality-scorecard",
        ],
        change_types=[
            dataplex_v1.MetadataFeed.Filters.ChangeType.CREATE,
            dataplex_v1.MetadataFeed.Filters.ChangeType.UPDATE,
            dataplex_v1.MetadataFeed.Filters.ChangeType.DELETE,
        ],
    ),
    pubsub_topic=f"projects/{cfg.project_id}/topics/{cfg.pubsub_topic}",
)

# Wait up to 10 minutes after creation for feed activation before smoke-testing delivery.
# client.create_metadata_feed(
#     parent=f"projects/{cfg.project_id}/locations/{cfg.resource_region}",
#     metadata_feed=feed,
#     metadata_feed_id="kc-ai-governance-feed",
# ).result(timeout=120)


# 2. Idempotent signature-only Pub/Sub consumer hydrating live state via lookup_entry.
def handle_feed_event(
    signature: dict[str, Any],
    *,
    catalog_client: Any,
    context_cache: dict[str, dict[str, Any]],
    seen_versions: dict[str, datetime],
) -> str:
    """Process one signature-only metadataFeed notification idempotently."""
    entry_name = str(signature["entry_name"])
    change_type = str(signature.get("change_type", "UPDATE")).upper()
    event_ts = datetime.fromisoformat(str(signature["event_time"]).replace("Z", "+00:00"))

    # Guard against duplicate or out-of-order redeliveries.
    prev_ts = seen_versions.get(entry_name)
    if prev_ts is not None and event_ts <= prev_ts:
        return "SKIPPED_STALE_OR_DUPLICATE"

    # Always evict stale cached YAML context first (fail-closed!).
    context_cache.pop(entry_name, None)
    seen_versions[entry_name] = event_ts

    if change_type == "DELETE":
        return "EVICTED_DELETED"

    # Hydrate authoritative entry metadata under consumer IAM.
    parent = "/".join(entry_name.split("/")[:4])
    try:
        hydrated = catalog_client.lookup_entry(
            name=parent,
            entry=entry_name,
            view=dataplex_v1.EntryView.FULL,
        )
    except Exception as exc:
        if "notfound" in type(exc).__name__.lower() or "404" in str(exc):
            return "EVICTED_NOT_FOUND"
        # Roll back seen_versions so Pub/Sub retry re-attempts hydration on transient errors.
        if prev_ts is None:
            seen_versions.pop(entry_name, None)
        else:
            seen_versions[entry_name] = prev_ts
        raise

    # Store only fresh hydrated governance metadata (re-run lookup_context lazily on next query).
    context_cache[entry_name] = {"hydrated_update_time": str(hydrated.update_time)}
    return "HYDRATED_AND_INVALIDATED"
```

Notice the subtle correctness detail on transient errors (`503`, quota exhaustion): the worker **evicts** the old cache entry immediately (fail-closed), then rolls back `seen_versions` before re-raising so Pub/Sub retries cleanly with exponential backoff (and routes persistent poison pills to a Dead-Letter Topic). Also notice how **filtering `aspect_types`** on the feed suppresses noisy irrelevant updates (like storage byte-count ticks) so your hydration worker never triggers a self-inflicted `LookupEntry` storm!

## Fine-Grained Access Control, Masking & Sovereignty

Catalog-level metadata gates (`check_metadata_gate`) stop accidental agent queries at `0 B`, yet they are an *application-layer* control. True enterprise sovereignty requires **database-enforced** access control in BigQuery paired with cryptographic and network perimeters so **even direct SQL execution** respects privacy and regional boundaries.

### BigQuery `DataPolicy` Dynamic Data Masking (Exempt Policy Tags)

As established in [Lecture 01](01_catalog_foundations_and_context_model.md), **BigQuery policy tags and taxonomies are explicitly exempt** from the `2026-06-01` Data Catalog deprecation. You attach a policy tag (for example `pii_email`, `pii_tax_id`, `pii_phone`) to sensitive columns on `kc_ai_workshop.kc_banking_customers_pii`, then bind a **BigQuery `DataPolicy`** (`bigquerydatapolicy.googleapis.com`) specifying a dynamic masking expression for principals holding `roles/bigquerydatapolicy.maskedReader` (while restricting `roles/datacatalog.categoryFineGrainedReader` strictly to break-glass compliance personnel):

| Column on `kc_banking_customers_pii` | Sample Synthetic Value | Predefined `DataPolicy` Masking Rule | What `maskedReader` Receives |
| :--- | :--- | :--- | :--- |
| `email_address` | `banking.synth1@example.com` | `EMAIL_MASK` | `XXXXX@example.com` |
| `synthetic_tax_id` | `000-00-1001` | `LAST_FOUR_CHARACTERS` | `XXXXXXX1001` |
| `phone_number` | `+1-555-0101` | `SHA256` (or `DEFAULT_MASKING_VALUE`) | Deterministic salted/hex hash (supports joins without exposing raw value) |
| `full_name` | `Synthetic Customer 1` | `ALWAYS_NULL` | `NULL` |

Dynamic masking preserves analytical utility: a query counting accounts by email domain or joining masked `acct_id` balances succeeds without ever returning unmasked customer identifiers to the analyst, BI dashboard, or LLM prompt!

An equivalent REST / `gcloud` payload defining an `EMAIL_MASK` data policy references the exempt policy tag resource:

```json
POST https://bigquerydatapolicy.googleapis.com/v1/projects/your-gcp-project-id/locations/us/dataPolicies
{
  "dataPolicyId": "kc_ai_mask_banking_email",
  "dataPolicyType": "DATA_MASKING_POLICY",
  "policyTag": "projects/your-gcp-project-id/locations/us/taxonomies/<TAXONOMY_ID>/policyTags/<EMAIL_TAG_ID>",
  "dataMaskingPolicy": {
    "predefinedExpression": "EMAIL_MASK"
  }
}
```

### Row-Level Security (`CREATE ROW ACCESS POLICY`)

Column masking hides *attributes*; **Row-Level Security (RLS)** hides *records* inside the same table so regional analysts (or region-scoped AI agents executing with delegated user identity) see only their permitted rows — without cloning separate tables per country!

```sql
-- Restrict EMEA retail analysts strictly to EMEA order rows.
CREATE OR REPLACE ROW ACCESS POLICY emea_retail_orders_only
ON `kc_ai_workshop.retail_fct_orders_certified`
GRANT TO ('group:retail-emea-analysts@example.com')
FILTER USING (region = 'EMEA');

-- Restrict US-WEST insurance underwriters strictly to US-WEST policies.
CREATE OR REPLACE ROW ACCESS POLICY us_west_policies_only
ON `kc_ai_workshop.ins_policy_master`
GRANT TO ('group:ins-us-west-team@example.com')
FILTER USING (territory = 'US-WEST');

-- CRITICAL: Preserve explicit full-table visibility for authorized admin/DQ identities!
CREATE OR REPLACE ROW ACCESS POLICY retail_orders_steward_full_access
ON `kc_ai_workshop.retail_fct_orders_certified`
GRANT TO ('group:retail-data-stewards@example.com')
FILTER USING (TRUE);
```

> [!WARNING]
> **The "0-Row Lockout" RLS Pitfall:** The moment you create the **first** row-access policy on a BigQuery table, BigQuery switches that table to **default-deny row filtering** for every principal *not* matched by at least one policy — including scheduled ETL jobs, Auto DQ scan `execution_identity` service accounts, and global analysts! Always create an explicit `FILTER USING (TRUE)` policy for authorized steward, DQ-scanner, and global-executive groups in the exact same deployment script. Also remember that multiple policies applying to the same user combine with logical **`OR`** (union of permitted rows).

### VPC-SC, CMEK, Data Residency & Preview Compliance Matrix

Sovereign architecture reviews demand complete honesty about which capabilities carry GA compliance attestations versus Preview exclusions. Never assume a Preview catalog feature inherits every perimeter guarantee of GA BigQuery!

| Capability | Stage | VPC-SC | CMEK | Key Operational / Compliance Caveat |
| :--- | :---: | :---: | :---: | :--- |
| **BigQuery Storage, `DataPolicy` & RLS** | GA | Supported | Supported | Policy tags exempt from `2026-06-01` Data Catalog deprecation; authoritative access plane. |
| **Universal Catalog Core (`Entry`, `AspectType`, Glossaries, `search_entries`)** | GA | Supported | Supported | Org-level encryption configs (`organizations.locations.encryptionConfigs`) govern CMEK. |
| **Data Products (`DataProductServiceClient`)** | GA / Controlled | Supported (`vpcsc-data-products`) | Verify regional matrix | `<= 50` assets, `<= 3` access groups; enforce perimeter bridges for cross-project assets. |
| **Metadata Change Feeds (`metadataFeeds`)** | GA | Supported (with Pub/Sub in perimeter) | Pub/Sub topic supports CMEK | Signature-only payload reduces bus exposure; hydrate under consumer IAM inside perimeter. |
| **Data Lineage (`datalineage.googleapis.com`)** | GA | Supported | **Not supported** | **`30-day` retention**; export to CMEK BigQuery for long-term regulated archives. |
| **Data Domains (`dataDomains`)** | Preview | Verify Preview limits | Verify Preview limits | `DataDomainServiceClient` absent from `2.22.0`; use REST v1 fallback. |
| **Governance Workflows (`changeRequests`)** | Preview | **Preview gap** | **Preview gap** | `90-day` TTL; `ApprovalWorkflowServiceClient` absent from `2.22.0`; keep PII out of summaries. |
| **Knowledge Studio & Context Sets (OKF `v0.2`)** | Preview | **Preview gap** | **Preview gap** | No GA CMEK/VPC-SC/DRZ guarantees yet; restrict to non-sensitive metadata until GA. |

## Operational Quotas & Event-Driven Cost Formulas

Compare **periodic catalog polling** against **event-driven `metadataFeeds` hydration** quantitatively to see why reactive invalidation dominates at enterprise scale.

### Polling vs. `metadataFeeds` RPC Volume Formula

Suppose an enterprise tracks \(E\) catalog entries, polls every \(\Delta t_{\text{poll}}\) minutes when using polling, or experiences an average metadata mutation rate of \(\lambda\) mutations per entry per day with Pub/Sub duplicate delivery factor \(\alpha \approx 1.02\) (`2%` at-least-once overhead) when using `metadataFeeds`:

$$
R_{\text{poll/day}} = E \cdot \frac{1440}{\Delta t_{\text{poll}}}, \qquad R_{\text{feed/day}} = E \cdot \lambda \cdot \alpha
$$

For \(E = 5{,}000\) certified tables, `5-minute` polling freshness (\(\Delta t_{\text{poll}} = 5\)), and `0.5` governance aspect updates per table per day (\(\lambda = 0.5\)):

```python
entries = 5_000
poll_interval_min = 5
mutations_per_entry_day = 0.5
dup_factor = 1.02

rpc_poll_day = entries * (1440 / poll_interval_min)
rpc_feed_day = entries * mutations_per_entry_day * dup_factor
reduction_pct = (1 - rpc_feed_day / rpc_poll_day) * 100
print(f"Polling: {rpc_poll_day:,.0f} RPCs/day | metadataFeeds: {rpc_feed_day:,.0f} RPCs/day ({reduction_pct:.2f}% fewer)")
# Polling: 1,440,000 RPCs/day | metadataFeeds: 2,550 RPCs/day (99.82% fewer)
```

Event-driven `metadataFeeds` cuts daily `LookupEntry` RPC traffic by **99.82%** (`1.44M` -> `2,550` RPCs/day) while tightening steady-state invalidation latency from up to `5` minutes down to a few seconds (once the one-time `10-minute` feed activation window passes).

### Module 04 Quotas & Operational Limits Summary

| Resource | Hard Limit / Bound | SDK (`2.22.0`) Access |
| :--- | :--- | :--- |
| **Data Domain nesting depth** | `5` levels | REST v1 (`build_data_domain_rest_request`) |
| **Direct subdomains / parent** | `50` subdomains | REST v1 |
| **Data Domains / region** | `1,000` domains | REST v1 |
| **Bound resources / Data Domain** | `500` resources | REST v1 (`dataDomains.bindings`) |
| **Data Assets / Data Product** | `50` assets | Native `DataProductServiceClient` |
| **Access Groups / Data Product** | `3` access groups | Native `DataProductServiceClient` |
| **Governance Workflow `changeRequests` TTL** | `90` days | REST v1 (`build_change_request_rest_request`) |
| **`metadataFeeds` activation lag** | `10` minutes | Native `CatalogServiceClient.create_metadata_feed` |
| **`metadataFeeds` delivery contract** | At-least-once, **signature-only** | Hydrate via `lookup_entry` with idempotent dedupe |

## Break-It Scenarios & Incident Postmortems

### Incident 01: `Raw` and `Curated` Data Domains Created an IAM Deadlock

**Symptom:** A company migrating off legacy Dataplex Lakes created two top-level Data Domains named `raw-domain` and `curated-domain`, binding all `480` tables across Retail, FinTech, Insurance, and Healthcare into `curated-domain`. Two weeks later, onboarding a 21st Healthcare dataset failed with a **`500`-resource domain cap** error, and Healthcare stewards accidentally approved a Retail KPI change request.

**Root Cause:** Modeling physical medallion stages (`Raw`/`Curated` Lake `Zones`) as logical `DataDomain`s collapsed four independent business units into a single domain container, breaching both domain separation of duties and the `500`-resource ceiling.

**Remediation:**

1. Refactor the hierarchy along business ownership (`retail-commerce`, `fintech-lending`, `insurance-claims`, `healthcare-ops`) with focused subdomains.
2. Express refinement stage (`GOLD`, `SILVER`, `BRONZE_ADHOC`) exclusively via the `official-data-product-spec` custom `AspectType`.
3. Bind datasets/Data Products cleanly so each domain stays well under `500` bound resources.

### Incident 02: `metadataFeeds` Smoke Test Flaked & Consumer Crashed on Missing `aspects`

**Symptom:** A new cache-invalidation service triggered two alerts on launch day. First, the post-deploy smoke test updated an entry `15` seconds after creating the `MetadataFeed`, saw zero Pub/Sub messages after `60` seconds, and rolled back the deployment. Second, once the feed began firing, the consumer crashed with `KeyError: 'aspects'` on every message and entered an infinite Pub/Sub redelivery loop.

**Root Cause:** The engineer violated two `metadataFeeds` invariants: (1) ignoring the **`10-minute` activation lag** after feed creation, and (2) assuming Pub/Sub messages carried full serialized `Entry` aspects instead of **signature-only** notifications.

**Remediation:**

1. Decouple feed creation (Terraform/bootstrap) from end-to-end event smoke tests, waiting past the `10-minute` activation window before declaring delivery failure.
2. Rewrite the consumer to treat Pub/Sub payloads as signatures only and call `lookup_entry(view=FULL)` for hydration, paired with a Dead-Letter Topic (`max_delivery_attempts = 5`) so unexpected schema errors never loop indefinitely.

### Incident 03: Adding One EMEA Row-Access Policy Broke Nightly Auto DQ Scans

**Symptom:** Five minutes after a security engineer executed `CREATE ROW ACCESS POLICY emea_retail_orders_only ON kc_ai_workshop.retail_fct_orders_certified`, US executives saw empty dashboards and the nightly Auto DQ scan failed `recent-orders-freshness` because `MAX(order_date)` returned `NULL`!

**Root Cause:** Adding the first row-access policy switched `retail_fct_orders_certified` to default-deny row filtering. Neither the US analysts group nor the Auto DQ scan's `execution_identity` service account matched `group:retail-emea-analysts@example.com`, so BigQuery silently returned `0` rows to both.

**Remediation:**

1. Deploy regional policies together with explicit `FILTER USING (TRUE)` policies for authorized global analysts, stewards, and the Auto DQ scan's dedicated `execution_identity` service account.
2. Test row-count invariants across at least three personas (regional analyst, global analyst, Auto DQ service account) in staging before touching production.

### Incident 04: Orphaned Data Product & Expired Governance Requests

**Symptom:** Following an employee's departure, `14` enrichment `changeRequests` silently disappeared after three months, and analysts attempting to add a 4th access group (`contractors`) to `retail-net-realized-margin` received `400 INVALID_ARGUMENT`.

**Root Cause:** The Data Product listed an individual employee's email as the sole owner instead of a Google Group, so pending `changeRequests` went unread past their **`90-day` TTL** and expired. Separately, the team exceeded the **`<= 3` access groups** limit per Data Product.

**Remediation:**

1. Enforce Google Group emails (`retail-data-stewards@example.com`) for `owner_emails` and all human `AccessGroup` principals via a CI policy check.
2. Map external contractor read permissions via a dedicated Google Group inside the existing `analysts` access group (or publish a separate restricted Data Product view) to stay within `<= 3` access groups.
3. Alert steward channels whenever any pending `ChangeRequest` passes `14` days without review.

## Architectural Design Trade-Offs

### Application-Layer Gate vs. Database-Layer FGAC

Never treat Knowledge Catalog's Layer 1 metadata gate (`check_metadata_gate`) as a replacement for BigQuery `DataPolicy` masking and row-access policies — each layer closes gaps the other cannot:

| Security Scenario | Layer 1 Metadata Gate (`0 B`) | BigQuery `DataPolicy` + RLS | Combined Result |
| :--- | :--- | :--- | :--- |
| Agent asks for `thelook_users_copy` emails | **Blocks at `0 B`** with helpful message | Masks/denies column if queried directly | Zero scan cost + hard database fallback. |
| EMEA user asks regional question on shared `GOLD` table | Allows table (table itself is `GOLD`!) | **Filters to `region = 'EMEA'` rows automatically** | Same Data Product serves all regions safely. |
| User runs direct SQL in BigQuery Studio bypassing agent | Bypassed (not invoked) | **Enforced inside BigQuery engine** | Zero privilege escalation via alternate UI. |
| `ins_claims_txn` fails Auto DQ freshness | **Blocks at `0 B`** | Allows read (RLS does not inspect DQ) | Stops stale-data AI hallucinations cleanly. |

### Shared Service Account vs. Delegated User Identity for AI Agents

When an AI agent queries a table protected by BigQuery RLS or `DataPolicy` dynamic masking, **whose identity executes the BigQuery job** determines which rows and masked columns come back:

1. **Shared Agent Service Account (`kc-ai-agent@...`):** Simple to provision and fits cleanly inside one Data Product `AccessGroup`, *yet* cannot distinguish an EMEA analyst from a US analyst on its own. Restrict shared-SA agents strictly to aggregated, non-PII, globally cleared Data Products — **never** grant a shared SA `roles/datacatalog.categoryFineGrainedReader` or unmasked cross-region PII!
2. **End-User Delegated Identity (OAuth 2.1 / 1P Propagation, see [Lecture 07](07_gemini_enterprise_federation_and_a2a.md)):** Executes BigQuery queries under the signed-in caller's IAM credentials so every `DataPolicy` mask and `CREATE ROW ACCESS POLICY` predicate fires natively per user — mandatory for multi-region or multi-tenant enterprise conversational analytics.

## Self-Check Review Questions

1. **Domain vs. Zone:** A colleague proposes three top-level Knowledge Catalog Data Domains: `bronze-raw`, `silver-staging`, and `gold-curated`. Explain why this is an anti-pattern and show the right way to represent both ownership and refinement tier.
2. **SDK vs. REST v1 Matrix (`2.22.0`):** Across Data Domains, Data Products, Governance Workflow `changeRequests`, and `metadataFeeds`, which two have native service clients in `google-cloud-dataplex==2.22.0`, and which two require REST v1 fallback helpers?
3. **Data Product Quotas:** A Retail Data Product currently bundles `48` tables and `3` access groups (`analysts`, `ai-agents`, `stewards`). Can you attach `4` more tables and add a `4th` access group (`auditors`)?
4. **Signature-Only Hydration:** Why do `metadataFeeds` Pub/Sub messages omit full `Entry` bodies and aspect values, what two delivery behaviors must your consumer tolerate, and how long does initial feed activation take?
5. **RLS Default-Deny:** Immediately after adding `CREATE ROW ACCESS POLICY us_west_only` on `ins_policy_master`, why does a `SELECT COUNT(*)` from your Auto DQ scanner service account suddenly return `0`?
6. **Compliance Transparency:** Which legacy policy construct remains fully supported after Data Catalog's `2026-06-01` deprecation to back BigQuery `DataPolicy` dynamic masking, and why should you keep regulated clinical literals out of `changeRequests` summaries today?

### Concise Answer Key

1. `Raw`/`Curated` describe physical storage stages (legacy Dataplex Lake **`Zones`**), whereas **Data Domains** model *business ownership* (`retail-commerce`, `fintech-lending`, `insurance-claims`, `healthcare-ops`). Putting all verticals in one `gold-curated` domain mixes IAM accountability and hits the `500`-resource cap. Model business verticals as `DataDomain`s and encode `GOLD`/`SILVER`/`BRONZE_ADHOC` via the `official-data-product-spec` custom `AspectType`.
2. **Native in `2.22.0`:** Data Products (`DataProductServiceClient`) and `metadataFeeds` (`CatalogServiceClient.create_metadata_feed`). **REST v1 fallback:** Data Domains (`DataDomainServiceClient` absent) and Governance Workflow `changeRequests` (`ApprovalWorkflowServiceClient` absent, though `dataplex_v1.ChangeRequest` proto exists).
3. **No on both counts.** `48 + 4 = 52` exceeds the **`<= 50` assets** cap, and adding `auditors` exceeds the **`<= 3` access groups** cap. Split into two cohesive Data Products (or drop low-value tables) and group auditors inside an existing read-only access group.
4. Omitting full bodies keeps messages compact and prevents unauthorized Pub/Sub subscribers from reading restricted metadata without catalog IAM checks (consumers hydrate via `lookup_entry` under their own IAM). Consumers must handle **at-least-once** delivery (duplicates and out-of-order events via idempotent deduplication) and wait up to **`10` minutes** for initial feed activation.
5. Adding the first row-access policy switches BigQuery tables to **default-deny row filtering** for every principal not matched by a policy. Add an explicit `FILTER USING (TRUE)` policy for the authorized Auto DQ `execution_identity` service account and steward group.
6. **BigQuery policy tags and taxonomies** are explicitly exempt from the `2026-06-01` deprecation. Governance Workflow `changeRequests` remain in **Preview** without full GA CMEK/VPC-SC/DRZ coverage (and expire after a `90-day` TTL), so keep sensitive/regulated values out of request descriptions.

## Companion Labs, Primers & Official Documentation

### Workshop Companions

- [Module 04 Overview](../04_data_domains_products_and_event_governance/README.md) · Lessons [`04.1`](../04_data_domains_products_and_event_governance/04.1_data_domains_vs_legacy_lake_zones/README.md), [`04.2`](../04_data_domains_products_and_event_governance/04.2_data_products_contracts_and_governance_workflows/README.md), [`04.3`](../04_data_domains_products_and_event_governance/04.3_event_driven_governance_with_metadata_feeds/README.md), [`04.4`](../04_data_domains_products_and_event_governance/04.4_fine_grained_access_masking_rls_and_sovereignty/README.md)
- Shared helpers & infra: [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py) · [`kc_ai_lab/safety.py`](../kc_ai_lab/safety.py) · [`infra/README.md`](../infra/README.md) · [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql)
- Architecture & quick reference: [ADR-04](../architectures/04_adr_domains_products_and_feeds.md) · [Cheatsheet 04](../cheatsheets/04_domains_products_feeds_and_compliance.md) · Previous: [Lecture 03](03_quality_profiling_insights_and_lineage.md) · Next: [Lecture 05 — Cross-Cloud Managed Connectivity & Looker Core Bridge](05_managed_connectivity_and_cross_cloud.md)

### Foundational Repository Primers

- [01 · Threat Model for LLM Apps](../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) — defense in depth across application gates and data-plane authorization
- [05 · LLMOps Lifecycle](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) — reactive cache invalidation, auditability, and approval workflows
- [06 · From EDA to Data Contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) — packaging consumer-facing data product SLAs
- [05 · Caching Layout and Cost](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) — balancing prompt-cache hit rates against safe invalidation

### Official Google Cloud Documentation

| Topic | Documentation |
| :--- | :--- |
| Data Domains | [Data domains overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview) · [Create data domains](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-create) · [Bindings overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview) · [REST `dataDomains`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.dataDomains) |
| Data Products | [Data products overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) · [Create data products](https://docs.cloud.google.com/knowledge-catalog/docs/create-data-products) · [Manage data products](https://docs.cloud.google.com/knowledge-catalog/docs/manage-data-products) · [VPC-SC for Data Products](https://docs.cloud.google.com/knowledge-catalog/docs/vpcsc-data-products) |
| Governance Workflows | [About governance workflows](https://docs.cloud.google.com/knowledge-catalog/docs/about-governance-workflows) · [Metadata change workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows) · [Manage requests](https://docs.cloud.google.com/knowledge-catalog/docs/manage-requests) · [REST `changeRequests`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.changeRequests) |
| Metadata Change Feeds | [Metadata change feeds overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) · [Receive metadata notifications](https://docs.cloud.google.com/knowledge-catalog/docs/receive-metadata-notifications) · [Troubleshoot feeds](https://docs.cloud.google.com/knowledge-catalog/docs/troubleshoot-metadata-change-feeds) · [REST `metadataFeeds`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.metadataFeeds) |
| IAM, Security & Compliance | [IAM and access control](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control) · [CMEK](https://docs.cloud.google.com/knowledge-catalog/docs/cmek) · [VPC Service Controls](https://docs.cloud.google.com/knowledge-catalog/docs/vpc-sc) · [Security, privacy & compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) · [Audit logging](https://docs.cloud.google.com/knowledge-catalog/docs/audit-logging) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
