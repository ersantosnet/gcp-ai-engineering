# Lecture 03 — Medallion Architecture: Physical, Logical, Copy-on-Write, and Hybrid

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Module:** [`03_medallion_architecture_physical_logical_and_hybrid`](../03_medallion_architecture_physical_logical_and_hybrid/README.md) (`03.1`–`03.4`, all `LIVE-CORE`)
**Navigation:** [Lectures Hub](./README.md) · [ADR 03](../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) · [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Official References](../references/README.md)

## Intuition First: Separating Quality Contracts from Byte Copies

Most teams treat Medallion architecture as a folder layout: drop files in a Bronze bucket, run a job that rewrites every column into a Silver bucket, and run another job that rewrites them again into a Gold bucket. That design confuses two independent engineering questions:

1. **Trust progression (logical contract):** Has this dataset moved from raw source fidelity (Bronze) to deduplicated, typed, conformed entities (Silver), and onward to SLA-backed business metrics (Gold)?
2. **Physical isolation (storage topology):** Does the transition require duplicating underlying Parquet or Capacitor blocks, or can metadata pointers, views, and access policies express the boundary without copying bytes?

Think of a publishing house. A proofreader does not typeset and print an entire duplicate warehouse of books to mark a chapter as reviewed. Instead, the master manuscript stays locked in a vault (immutable Bronze), editors attach status stamps and issue targeted delta proofs (Logical metadata and Copy-on-Write branches), and only the finalized retail edition goes to mass print in the exact format readers want (materialized Gold `DataProducts`).

Every unnecessary physical hop imposes the **3x Medallion Hop Tax**: multiplied active storage, compounded Time Travel and Fail-Safe retention on churned tables, extra pipeline orchestration latency, additional schema-drift surfaces, and duplicated IAM auditing. This chapter builds a quantitative and security-first method for placing every Medallion boundary in the right tier—Pure Physical, Copy-on-Write, Pure Logical, or Hybrid—and for sharing Gold products safely across organizational boundaries.

## Four-Way Medallion Storage Mechanics

```mermaid
flowchart LR
    subgraph Physical["1. Pure Physical"]
        PB["Bronze<br/>(WORM Bucket / BQ LOGICAL)"] -->|"Full Rewrite"| PS["Silver<br/>(Separate Dataset / Catalog)"]
        PS -->|"Full Rewrite"| PG["Gold<br/>(Separate Dataset / Catalog)"]
    end

    subgraph CoW["2. Copy-on-Write / Zero-Copy"]
        CB["Bronze Base Blocks"] -.->|"Metadata Pointer"| CS["BQ CLONE / Snapshot<br/>or Iceberg WAP Branch"]
        CS -->|"Delta Blocks Only"| CG["Fast-Forward Main<br/>(Atomic Swap)"]
    end

    subgraph Logical["3. Pure Logical"]
        LB["Single Physical Store<br/>(Managed Folders + Base Tables)"] -.->|"DataDomain + AspectType"| LS["Authorized Dataset<br/>(Silver/Gold Views + RLS)"]
    end

    subgraph Hybrid["4. Hybrid Enterprise Default"]
        HB["Immutable WORM Bronze"] -.->|"Logical Views / Streaming"| HS["Silver Subdomain<br/>(Selective Materialization)"]
        HS -->|"Materialize Hot SLAs"| HG["Certified Gold DataProduct<br/>(Approval Workflows + Clean Room)"]
    end
```

### 1. Pure Physical Medallion

In a pure physical topology, each tier maps to distinct physical containers: separate Cloud Storage buckets (for example, `bronze-worm`, `silver-curated`, `gold-serving`), separate BigQuery datasets (`lakehouse_bronze` using `LOGICAL` storage billing for high-churn ingestion, `lakehouse_silver` and `lakehouse_gold` using `PHYSICAL` storage billing when Capacitor compression exceeds the retention-adjusted break-even), or separate Lakehouse runtime catalogs.

Physical separation is justified when concrete compliance or physics constraints hold:

- **Immutable WORM compliance:** Cloud Storage **Bucket Lock** locks a retention policy cryptographically so raw Bronze payloads cannot be deleted or overwritten—even by project owners—until the regulatory horizon expires.
- **Independent cryptographic custody:** Distinct Cloud KMS CMEK or Cloud EKM keys let security teams rotate or revoke access to raw PII in Bronze without breaking aggregated Gold analytics.
- **Distinct VPC Service Controls perimeters:** High-sensitivity landing zones stay isolated from broad BI consumer projects.
- **Storage-billing mismatch:** High-churn staging tables burn physical Time Travel and Fail-Safe storage if placed inside a `PHYSICAL`-billed dataset; keeping Bronze in a `LOGICAL`-billed dataset prevents surprise retention multipliers.

### 2. Copy-on-Write (CoW) and Zero-Copy Bridging

Copy-on-Write decouples logical independence from physical duplication. Both BigQuery managed storage and Apache Iceberg implement immutable block or file graphs:

- **BigQuery Table Clones (`CREATE TABLE ... CLONE ...`):** Creates a writable, independent table that initially shares every Capacitor storage block with the base table at zero incremental byte cost. You pay storage only for **delta blocks** inserted, updated, or deleted after the clone diverges—plus base blocks retained if the source table is modified or dropped. Clones support point-in-time references via `FOR SYSTEM_TIME AS OF` within the Time Travel window and can be cloned across datasets in the same region and project (or across projects with appropriate IAM).
- **BigQuery Table Snapshots (`CREATE SNAPSHOT TABLE ... CLONE ...`):** Creates an immutable, read-only point-in-time backup that outlives BigQuery's 7-day Time Travel ceiling. Like clones, snapshots store only byte deltas relative to the live base table and support `expiration_timestamp` for automated retention hygiene.
- **Apache Iceberg Write-Audit-Publish (WAP):** Iceberg snapshots form an immutable directed acyclic graph (`metadata.json` -> manifest list -> manifest files -> Parquet data files). A pipeline creates an audit **branch** (such as `audit_2026_06_01`), appends or merges new data exclusively onto that branch, executes data-quality assertions against the isolated branch, and atomically fast-forwards `main` once every assertion passes. Named **tags** pin regulatory releases or ML training datasets indefinitely without duplicating Parquet objects.

> [!WARNING]
> **Automatic Iceberg Garbage-Collection Caveat (`table-options`):** When `gcp.biglake.table-management.enabled` is set to `'true'` on a Lakehouse Iceberg REST catalog table (which requires `gcp.biglake.bigquery-dml.enabled = 'true'`), Lakehouse automates background snapshot expiration (default `5` days via `history.expire.max-snapshot-age-ms`, recommended max `7` days; default `history.expire.min-snapshots-to-keep = 1`) and coalesce compaction toward `256 MB` target files (for files averaging below 50% of target size, forcibly triggered every `24` hours if eligible; `zstd` and `snappy` compression only). **Snapshot expiration is skipped completely while any Iceberg tag or branch exists on the table**, and orphan files are not automatically deleted. Teams using WAP must drop temporary audit branches immediately after fast-forwarding `main` so expired snapshots do not accumulate unbounded Cloud Storage costs.

### 3. Formula #2: Medallion Storage Amplification Factor

To compare storage footprints without guesswork, `lakehouse_lab.medallion_model.medallion_storage_amplification()` models the deterministic amplification factor $A$ relative to a Bronze dataset of size $B$ (in TiB), tier count $T$, fractional daily churn $c = p / 100$ (where $p$ is `daily_churn_pct`), retention horizon $R$ days, and BigQuery/Iceberg short-window retention $w = \min(R, 7)$:

$$
A_{\text{physical}} = T + (T - 1) \cdot c \cdot w, \qquad A_{\text{logical}} = 1.0
$$

$$
A_{\text{cow}} = 1 + (T - 1) \cdot \min\bigl(1, 0.25 \cdot c \cdot \min(R, 30)\bigr)
$$

$$
A_{\text{hybrid}} = 1 + 0.55 \cdot \max(T - 2, 1) \cdot (1 + 0.5 \cdot c \cdot w)
$$

For deeper probability, scaling, and distributed systems intuition behind storage-versus-compute amortization, see the [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb). In Python:

```python
from lakehouse_lab.medallion_model import compare_medallion_patterns

rows = compare_medallion_patterns(
    bronze_tb=10.0, daily_churn_pct=5.0, retention_days=30, tier_count=3
)
# Physical: 3.70x (37.0 TiB), CoW: 1.75x (17.5 TiB), Logical: 1.00x (10.0 TiB), Hybrid: 1.65x (16.46 TiB)
```

*Note:* These figures represent a **deterministic analytical pricing model** calibrated to dated public reference rates in `lakehouse_lab/pricing.json`, not live billing telemetry. Storage savings in Pure Logical (`1.00x`) must always be weighed against **repeated view recomputation** when hundreds of dashboards hit unmaterialized joins every hour.

## Pure Logical Medallion Internals and Break-It #5 Forensics

Pure Logical Medallion retains a single physical footprint while separating ownership, discovery, tier semantics, and access boundaries through **Knowledge Catalog** (formerly Dataplex Universal Catalog; APIs remain `dataplex.googleapis.com`) and **BigQuery / GCS policy primitives**.

### Logical Building Blocks

| Layer | Google Cloud Primitive | Operational Scope & Key Constraint |
| :--- | :--- | :--- |
| **Ownership & Mesh Hierarchy** | Knowledge Catalog `DataDomain` & Subdomains (`projects.locations.dataDomains`) | Decouples logical organization from GCP folders/projects. Top-level domains map to business units; subdomains map to lifecycle stages (**Raw / landing**, **Curated / processing**, **Published / analytics**). Key roles: `roles/dataplex.dataDomainEditor`, `roles/dataplex.dataDomainEntryReader`, `roles/dataplex.dataDomainViewer`. |
| **Physical-to-Logical Attachment** | `DataDomainBinding` (`projects.locations.dataDomains.bindings`) | Links projects, data products, BigQuery datasets/tables, Dataform repos, Dataproc Metastore databases/tables, Spanner databases, BigLake tables, AlloyDB instances, and Gemini Enterprise Agent Platform datasets. Binding a container cascades to descendants unless overridden by a child binding. |
| **Semantic Tier Tagging** | `AspectType` (`MetadataTemplate`) & `Aspect` | Reusable JSON schema supporting `string`, `integer`/`number`, `boolean`, `enum`, `datetime`/`timestamp`, `record`, `array`, and `map`. Attach atomically to an `Entry`, column (`Schema.<field_name>`), or `EntryLink`. Combine custom tier specs (`product_tier`: `GOLD_CRITICAL`, `SILVER_STANDARD`, `BRONZE_ADHOC`; `data_stage`: `raw`, `curated`, `published`, `transient`) with system aspect `dataplex-types.global.contacts` and `sensitive-data-protection-profile`. Deploy `global` or regional. |
| **Object-Store Sub-Prefix IAM** | Cloud Storage Managed Folders | Grants distinct IAM policies on prefixes (`bronze/`, `silver/`, `gold/`) inside a single bucket without bucket sprawl. Requires **Uniform Bucket-Level Access (UBLA)**; supported on both flat and Hierarchical Namespace (HNS) buckets. |
| **Column Governance Tags** | Resource Manager Data Governance Tags (`purpose=DATA_GOVERNANCE`) | Attached directly to BigQuery table columns (`1` per column, up to `1,000` unique tags per table) to drive column-level security and dynamic masking, plus dataset/table IAM Conditions via `resource.matchTag()`. |
| **Row-Level Security (RLS)** | `CREATE ROW ACCESS POLICY ... FILTER USING (...)` | Restricts rows inside a single organization using `SESSION_USER()`, lookup subqueries, or `TRUE`. Automatically grants system-managed `roles/bigquery.filteredDataViewer` (never assign that role manually via IAM). |

### Authorized Views vs. Authorized Datasets vs. Authorized Routines

When downstream consumers should read curated Silver or Gold projections without direct IAM access to Bronze tables, choose among three authorization primitives:

| Dimension | Authorized Views | Authorized Datasets | Authorized Routines |
| :--- | :--- | :--- | :--- |
| **Granularity** | Individual logical or materialized view | All current **and future** views inside a designated dataset | Individual UDF, Table-Valued Function (TVF), or stored procedure |
| **Source ACL Quota** | Counts toward the **`2,500` total authorized resources** cap per dataset ACL | **1 slot** covers all views in the dataset—bypasses the `2,500`-ACL ceiling | Counts toward the **`2,500` total authorized resources** cap per dataset ACL |
| **Maintenance Overhead** | Requires `bigquery.datasets.update`, `getIamPolicy`, and `setIamPolicy` on source for every new view | Authorize dataset once; adding views needs only `datasets.get` + `tables.getData` on shared source and `tables.create`/`update` on authorized dataset | Authorize per routine via Console, `bq`, or REST API |
| **Security & Lifecycle Risk** | Query plans expose view definitions (project/dataset IDs); never embed secrets in view SQL | Every future view added to the dataset inherits source access—lock down `tables.create`/`update` tightly | Stored procedures hold DDL/DML access and bypass IAM—restrict to trusted principals. **`CREATE OR REPLACE` or `routines.update` expires authorization** |
| **Region & Replica Limits** | Same regional location required; VPC-SC checks both projects | Same region; cannot be created in a secondary replica | Cannot be created in a secondary replica |

### Break-It #5 Failure Forensics

Three subtle operational traps break logical Medallion platforms in production:

1. **`DataDomainBinding` Preview Non-Revocation:** Knowledge Catalog validates the domain principal's IAM permission on the target resource **only at binding creation time**. Revoking the domain principal's IAM role afterward does **not** automatically unbind the resource. Remediation: run explicit `bindings.delete` calls inside automated offboarding playbooks and reconcile bindings continuously.
2. **Immutable `AspectType` Breaking Changes:** Once deployed, `AspectType` fields only permit **additive** changes. Renaming a field, narrowing a primitive type, or deleting an `enum` value fails. Remediation: maintain forward-compatible additive templates or publish a new versioned resource ID (for example, `medallion-tier-spec-v2`) with dual-read migration before deprecating `v1`.
3. **Authorized Routine `CREATE OR REPLACE` Expiry & the `2,500`-ACL Wall:** Updating an authorized routine via `CREATE OR REPLACE` or `routines.update` silently invalidates its authorization against the source dataset. Stale entries clear asynchronously within up to `24` hours; to restore consumer queries immediately, operators must explicitly remove the stale routine entry from the source dataset ACL and re-add the updated routine. Separately, registering thousands of per-tenant views directly onto a source dataset hits BigQuery's `2,500` authorized-resource ACL ceiling; move views into an **Authorized Dataset** instead.

## Hybrid Enterprise Medallion, Certified Data Products, and Analytical Modeling

Production enterprises converge on a **Hybrid Medallion**: physical immutable WORM Bronze (for auditability, replay, and billing isolation), predominantly logical Silver views (materializing only expensive deduplication, CDC merges, or multi-engine Iceberg joins), and **materialized, certified Gold Knowledge Catalog `DataProducts`** where predictable latency, SLA contracts, and business semantics justify the extra `~0.65x` storage footprint.

### Certified `DataProducts` and `ApprovalWorkflowService` (`changeRequests`)

Knowledge Catalog packages Gold assets into discoverable **`DataProduct`** resources (`projects.locations.dataProducts` / `DataProductService`) containing `ownerEmails`, rich-text `overview` docs, custom governance aspects, and system **contract** aspects (refresh cadence, frequency, and thresholds):

- **Child `DataAssets`:** Reference BigQuery datasets, tables, views, routines, models, and external tables; Cloud Storage buckets; Gemini Enterprise Agent Platform datasets and models; and Iceberg REST Catalog catalogs, namespaces, and tables—up to **`50` assets per data product** within the **same Google Cloud location**.
- **Access Groups (`AccessGroups`):** Up to **`3` access groups** per data product (for example, `Analyst`, `Steward`, `MlReader`) map human-friendly aliases to Google Groups or producer service accounts. Each `DataAsset` specifies `accessGroupConfigs` translating those aliases to concrete IAM roles (such as `roles/bigquery.dataViewer`). Cross-project Data Mesh setups require explicit VPC Service Controls ingress and egress rules bridging caller, data-product, source, and aspect-type projects.
- **Self-Service Approval Workflows (`ApprovalWorkflowService`):** Consumers invoke `dataProducts.requestAccess` (creating a `dataProductAccessRequest` under `projects.locations.changeRequests`; service account impersonation uses `roles/iam.serviceAccountTokenCreator`). Metadata proposals also route through `changeRequests` via single-resource methods (`glossaries:requestGlossaryChange`, `entryGroups:requestCatalogChange`) or batch proposals (`entryGroups:requestBatchMetadataChange`).

```mermaid
stateDiagram-v2
    [*] --> NEW: "Submit changeRequest (TTL 90d)"
    NEW --> NEW: "patch() while NEW"
    NEW --> APPROVED: "approve() by workflowApprover"
    NEW --> REJECTED: "reject() with rationale"
    NEW --> EXPIRED: "90-day TTL elapsed"
    APPROVED --> REVOKED: "revoke() access"
```

Keep three operational guardrails front of mind for `changeRequests`:

1. **Batch limit (`<= 250` operations):** `requestBatchMetadataChange` accepts at most `250` operations per request. Split larger migrations into deterministic chunks.
2. **No transactional rollback:** Batch metadata approvals execute item-by-item without all-or-nothing rollback. A failure at operation `187` leaves operations `1..186` applied, so every batch submission must be **idempotent** and logged for compensating replay.
3. **`90`-day TTL and RBAC split:** Unreviewed `NEW` requests transition automatically to `EXPIRED` after `90` days. Separate requester (`roles/dataplex.catalogViewer`), approver (`roles/dataplex.workflowApprover`, `roles/dataplex.catalogEditor`, or `roles/dataplex.entryOwner`), and workflow administrator (`roles/dataplex.workflowAdmin`) permissions.

### Dimensional and Analytical Modeling Patterns

Medallion defines *data maturity*; modeling defines *table shape*. Choosing the wrong shape inside Silver or Gold recreates the hop tax under a different name:

| Modeling Pattern | Typical Tier | Strength on BigQuery / Iceberg | Watchpoint / Trade-Off |
| :--- | :---: | :--- | :--- |
| **Kimball Star Schema** (e.g., `tpc_ds_1g` `store_sales` + `date_dim` / `customer` / `item`) | Gold (Conformed BI) | Shared conformed dimensions, minimal redundancy, clean semantic-layer joins (LookML / MetricFlow) | Each referenced table incurs BigQuery's `10 MiB` on-demand minimum scan floor (Formula #5) on tiny queries |
| **One Big Table (OBT)** | Gold / Platinum (High-Speed Serving & ML) | Denormalized wide columns leverage Capacitor/Parquet columnar projection and nested `ARRAY<STRUCT<...>>` with zero runtime joins | Updating a single dimension attribute rewrites affected partitions unless paired with Iceberg v3 deletion vectors or MVs |
| **Data Vault 2.0** (Hubs, Links, Satellites) | Silver (Auditable Enterprise Integration) | Parallel multi-source loading, full historization, hash-key separation of business keys (`Hub`), relationships (`Link`), and attributes (`Satellite`) | Excessive join depth hurts direct BI performance—expose Point-in-Time (`PIT`) and Bridge tables in Gold |
| **`RANGE<DATE>` Temporal SCD Type 2** | Silver & Gold | Native half-open `[start, end)` intervals with `RANGE_CONTAINS`, `RANGE_INTERSECT`, and `RANGE_SESSIONIZE` eliminate fragile `BETWEEN` off-by-one bugs | Validate non-overlapping intervals per business key via assertions before publishing Gold |
| **Zone 0 (Transient) & Platinum (App Serving)** | Pre-Bronze / Post-Gold | **Zone 0** isolates untrusted/quarantined drops before WORM Bronze; **Platinum** adds BI Engine, Materialized Views, or Feature Store serving | Never add Zone 0 or Platinum by default; justify every extra materialization with an explicit latency, compliance, or cost SLA |

## Cross-Organization Sharing, Differential Privacy, Confidential Space, and Break-It #6

Internal sharing inside one organization relies on IAM, Authorized Datasets, RLS, and `DataProducts`. **Cross-organization sharing changes the threat model fundamentally**: the consumer owns the query project, writes arbitrary SQL predicates, observes query latencies, and can correlate results with external datasets.

### BigQuery Sharing (Analytics Hub) & Custom Org Policy CEL Constraints

BigQuery Sharing (Analytics Hub) provides live, zero-copy publish-and-subscribe distribution across projects and organizations:

- **Linked Datasets:** Publishers register BigQuery datasets, authorized views, routines, or ML models inside a `DataExchange` `Listing`. Subscribers mount a read-only **linked dataset**—a live metadata pointer with zero data copying. Subscribers pay compute in their own projects while publishers retain storage ownership.
- **Pub/Sub Stream Sharing:** Publishes live event streams directly as Analytics Hub listings (`pubsubTopic.topic`, `pubsubTopic.dataAffinityRegions`).
- **Cloud Marketplace Commercialization:** Packages private or commercial listings with Google Cloud billing and entitlement tracking.
- **Delta Sharing Interoperability:** When external consumers run non-Google platforms supporting the open Delta Sharing protocol (including SAP Business Data Cloud covered in Module `07`), Lakehouse federates and exchanges zero-copy shares without forcing Parquet re-serialization.
- **Custom Organization Policy Constraints:** Enforce CEL guardrails at org, folder, or project scope on `analyticshub.googleapis.com/DataExchange` and `analyticshub.googleapis.com/Listing` (configured via Console or `gcloud org-policies set-custom-constraint` / `set-policy`). Common policies deny `resource.discoveryType == 'DISCOVERY_TYPE_PUBLIC'`, enforce Data Clean Room exchanges via `has(resource.sharingEnvironmentConfig.dcrExchangeConfig)`, and mandate subscriber audit logging via `resource.logLinkedDatasetQueryUserEmail == true`. Key caveats: constraints evaluate **only on `CREATE` and `UPDATE`** (existing resources are untouched until modified; dry-run mode checks existing exchanges/listings **except existing Data Clean Room listings**), and `resource.bigqueryDataset.replicaLocations` values must be lowercase.

### Break-It #6: Why Cross-Org RLS Leaks — Differential Privacy vs. Confidential Space

Google Cloud explicitly advises keeping **Row-Level Security (`CREATE ROW ACCESS POLICY`) strictly within a single organization**. Across untrusted organizations, RLS protects direct row projection but remains vulnerable to **differencing attacks** (intersecting overlapping cohorts of size `N` and `N - 1`), **error-oracle side channels** (for example, forcing divide-by-zero in a predicate evaluated on hidden values if query ordering leaks), and **timing side channels**.

Two complementary mechanisms close this cross-organization gap:

1. **BigQuery Differential Privacy (`SELECT WITH DIFFERENTIAL_PRIVACY`) & Data Clean Rooms:**
   - Adds mathematically calibrated random noise to supported aggregates (`AVG`, `COUNT`, `SUM`, `PERCENTILE_CONT`; no multi-level aggregation) over **exactly one** groupable `privacy_unit_column`.
   - Core parameters: `epsilon` (privacy-loss parameter; higher `epsilon` adds less noise), `delta` (failure probability bound), and `max_groups_contributed` (caps how many `GROUP BY` buckets one entity can influence; BigQuery uses `max_groups_contributed`, not `kappa`). For the probabilistic foundation of calibrated noise and information leakage bounds, review [Probability and Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb).
   - **Contribution clamping:** Prefer **explicit clamping** (`contribution_bounds_per_group => (lo, hi)` for `AVG`/`COUNT`/`SUM`; `contribution_bounds_per_row => (lo, hi)` for `PERCENTILE_CONT`; `NUMERIC`/`BIGNUMERIC` disallowed). Omitting bounds triggers **implicit clamping**, which spends part of the `epsilon` budget estimating bounds and increases output noise (or fails on small groups).
   - **Data Clean Room cumulative budgets (DP enforcement GA; parameter-driven budgeting Preview):** Publishers attach a JSON `privacy_policy` to shared views declaring `max_epsilon_per_query` (`0.001`–`1e+15`), `epsilon_budget` (`0.001`–`1e+15`), `delta_per_query` (`1e-15`–`1`), `delta_budget` (`1e-15`–`1000`), and `max_groups_contributed`, paired with `join_restriction_policy` (`JOIN_ALL`, `JOIN_ANY`, `JOIN_BLOCKED`, `JOIN_NOT_REQUIRED`). Running queries deduct budget upfront and refund it upon failure or cancellation; **once exhausted, every subsequent query fails** until the publisher alters or recreates the view.
2. **Confidential Space (Hardware-Isolated TEEs for Multi-Party Analytics & ML):**
   - When collaborators must run arbitrary Python, custom entity resolution, or joint ML model training—workloads that SQL-only differentially private aggregates cannot express—**Confidential Space** executes containerized code on a hardened OS inside a **Confidential VM** backed by hardware Trusted Execution Environments (**AMD SEV**, **Intel TDX**, or **Intel TDX with NVIDIA Confidential Computing**).
   - Separates **data collaborators**, **workload authors**, and **workload operators** into mutually distrusting roles. Collaborators store encrypted objects in Cloud Storage or BigQuery and bind Cloud KMS decryption permissions to a **Workload Identity Pool** whose attribute conditions verify remote attestation tokens (from Google Cloud Attestation or Intel Trust Authority). Only the exact signed, approved container image running in a genuine TEE can unwrap keys. *(Note: Optional client-side split-trust envelope encryption utilities such as `STET` may pair with Confidential Space in custom KMS flows; treat `STET` operational flags as pending empirical probe against your target Confidential Space image before production adoption.)*

## End-to-End 7-Dimension Placement Summary

| Architectural Need | Recommended Pattern | Primary GCP Control |
| :--- | :--- | :--- |
| Regulatory 7-year raw audit log | **Pure Physical** | GCS Bucket Lock (WORM) + `lakehouse_bronze` (`LOGICAL` billing) |
| QA sandbox & atomic batch validation | **Copy-on-Write** | BigQuery `CREATE TABLE CLONE` / Iceberg WAP branch (drop branch post-publish!) |
| Single-org department isolation (`> 2,500` views) | **Pure Logical** | Knowledge Catalog `DataDomain` + `AspectType` + **Authorized Dataset** + single-org RLS |
| Enterprise BI serving with SLA & self-service | **Hybrid Default** | WORM Bronze + logical Silver + certified Gold `DataProduct` + `ApprovalWorkflowService` |
| Cross-org SQL aggregation over sensitive entities | **Zero-Copy Clean Room** | Analytics Hub Data Clean Room + `WITH DIFFERENTIAL_PRIVACY` + `epsilon_budget` |
| Cross-org joint ML training / custom Python | **Confidential Computing** | Confidential Space TEE (AMD SEV / Intel TDX) + Workload Identity Pool attestation |

## Review Questions & Worked Answers

1. **Why can leaving a single Iceberg release tag or forgotten WAP audit branch unexpectedly inflate Cloud Storage bills on a Lakehouse Iceberg REST catalog table?**
   - *Answer:* Automatic Lakehouse table management (`gcp.biglake.table-management.enabled = 'true'`) skips snapshot expiration/GC entirely whenever **any** branch or tag exists on the table, and does not delete orphan files automatically. Drop temporary WAP audit branches immediately after fast-forwarding `main` and schedule explicit maintenance when long-lived tags are required.
2. **An architect exposes `3,200` per-customer BigQuery views directly as Authorized Views on a single Bronze dataset and hits a deployment error. Simultaneously, updating an Authorized TVF via `CREATE OR REPLACE` breaks downstream dashboards. What caused each failure and how do you fix both?**
   - *Answer:* BigQuery limits a single dataset ACL to **`2,500` total authorized resources**; grouping the views into one **Authorized Dataset** consumes a single ACL entry and bypasses the limit (provided `tables.create`/`update` on the authorized dataset is strictly controlled). Modifying an Authorized Routine with `CREATE OR REPLACE` or `routines.update` **expires its authorization**; stale entries clear automatically within 24 hours, so immediate recovery requires removing the stale entry from the source dataset ACL and re-authorizing the routine.
3. **A batch metadata migration submits `400` aspect updates in one `requestBatchMetadataChange` call, and a team assumes a failure on item `200` rolls back items `1..199`. Identify both errors.**
   - *Answer:* First, `requestBatchMetadataChange` enforces a hard maximum of **`250` operations per batch**, so `400` operations must be chunked into at least two requests. Second, `ApprovalWorkflowService` executes batch operations **without transactional rollback**, meaning items `1..199` remain committed; operations must be designed to be idempotent with checkpointed retry logs.
4. **Why does omitting `contribution_bounds_per_group` inside `SELECT WITH DIFFERENTIAL_PRIVACY` degrade accuracy on small tables, and what happens when a Data Clean Room view reaches its `epsilon_budget`?**
   - *Answer:* Omitting explicit bounds forces **implicit clamping**, which consumes part of the query's `epsilon` privacy budget to infer bounds from the data—yielding noisier aggregates and risking failures or underreporting on small groups. In a Data Clean Room, running queries reserve budget upfront (refunded on failure or cancellation); once cumulative `epsilon_budget` (or `delta_budget`) is exhausted, the view rejects all further queries until updated via `ALTER VIEW` or recreated by the data contributor.

## Official Documentation References

- [Lakehouse Table Options & Auto Table Management](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [Lakehouse Manage Tables](https://docs.cloud.google.com/lakehouse/docs/manage-tables)
- [BigQuery Table Clones Introduction](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [BigQuery Table Snapshots](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)
- [Knowledge Catalog Data Domains Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview)
- [Knowledge Catalog Data Domain Bindings](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview)
- [Knowledge Catalog Data Products Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview)
- [Knowledge Catalog Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [BigQuery Authorized Views](https://docs.cloud.google.com/bigquery/docs/authorized-views)
- [BigQuery Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets)
- [BigQuery Authorized Routines](https://docs.cloud.google.com/bigquery/docs/authorized-routines)
- [BigQuery Row-Level Security](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [BigQuery Column-Level Security](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Analytics Hub Custom Organization Policy Constraints](https://docs.cloud.google.com/bigquery/docs/analytics-hub-custom-constraints)
- [BigQuery Data Clean Rooms](https://docs.cloud.google.com/bigquery/docs/data-clean-rooms)
- [BigQuery Differential Privacy](https://docs.cloud.google.com/bigquery/docs/differential-privacy)
- [Confidential Space Documentation](https://docs.cloud.google.com/confidential-computing/confidential-space/docs)
- [Apache Iceberg Branching and Tagging](https://iceberg.apache.org/docs/latest/branching/)
- [Delta Sharing Protocol Overview](https://docs.delta.io/delta-sharing/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
