# Lecture 04 — Knowledge Catalog Governance, Quality, Lineage & Sensitive Data Protection

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Companion Module:** [Module 04 — Knowledge Catalog Governance, Quality, Lineage & SDP](../04_knowledge_catalog_governance_quality_and_lineage/README.md) (`04.1`–`04.4`, all `LIVE-CORE`)
**Companion ADR:** [ADR 04 — Knowledge Catalog, OpenLineage & SDP Control Plane](../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md)
**Navigation:** [Lectures Hub](./README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [References Hub](../references/README.md)

## 1. Intuition First: Why Governance Is an Active Plane, Not a Wiki

Imagine running an international airport where airlines paint plane tail numbers onto spreadsheets once a quarter, security checkpoints inspect luggage at only one of four terminals, and air-traffic control keeps no flight plans connecting inbound arrivals to outbound connections. Every delay triggers manual radio calls because no system holds live operational truth.

Most first-generation data lakes fail for the exact same reason. Teams build passive wiki catalogs updated by human goodwill, bolt data quality checks onto individual scripts after dashboards break, lose column provenance whenever data crosses from Spark to BigQuery or from Amazon S3 into GCS, and copy masking rules unevenly across engines.

**Knowledge Catalog** (formerly Dataplex Universal Catalog; Google Cloud retains the technical APIs `dataplex.googleapis.com` and `datalineage.googleapis.com`) turns governance into a programmable, event-driven control plane paired with **Sensitive Data Protection (Cloud DLP)** and **Regional Model Armor**. Four design pillars unify this control plane:

1. **Continuous Metadata Capture (`04.1`):** Automated discovery, managed third-party connectors, bulk business glossaries, AI-generated `DataDocumentationSpec` insights, automatic `schema-join` discovery, and Pub/Sub Metadata Change Feeds keep catalog entries synchronized with physical storage.
2. **Statistical & Semantic Verification (`04.2`):** Serverless profiling (`STANDARD` and `LIGHTWEIGHT`), unstructured `GraphProfile` inference over object tables, policy-as-code Auto Data Quality (`DataScan`), ADK metadata enrichment agents (`gemini-3.8-flash`), CEL custom organization policy constraints, and Hive-partitioned `.jsonl` exports make quality enforceable in CI/CD.
3. **Graph Provenance & Agent-Safe Discovery (`04.3`):** OpenLineage (`processOpenLineageRunEvent`), three hosted Knowledge Catalog Remote MCP endpoints, multi-region impact analysis, and fail-closed FQN validation (`validate_dataplex_fqn`) let both SREs and AI agents trace blast radius and PII flow safely.
4. **Defense-in-Depth Privacy & Compute Delegation (`04.4`):** Multi-cloud SDP discovery (BigQuery/BigLake, GCS, Vertex AI datasets, Amazon S3), `DataPolicy` v2 dynamic data masking, cross-location policy tag replication, `DLP_DETERMINISTIC_ENCRYPT`, Spark-BigQuery Connector compute delegation, and **Cloud DLP v2 strictly before Regional Model Armor** close cross-engine and AI exfiltration paths.

> **Math Intuition Bridge:** Connect the operational sizing rules in this chapter to first-principles notebooks in [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Hashing & Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), [Probability & Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb), and [Distributed Aggregation & Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## 2. End-to-End Governance Dataflow

```mermaid
flowchart LR
    subgraph Physical["Physical & Multi-Cloud Storage"]
        GCS["GCS HNS Buckets<br/>& Object Tables"]
        BQ["BigQuery Native &<br/>Managed Iceberg"]
        IRC["Lakehouse Iceberg REST<br/>(P.C.N.T) & Hive"]
        EXT["dbt / Unity Catalog /<br/>SAP BDC / S3 / Vertex AI"]
    end

    subgraph Catalog["Knowledge Catalog Plane"]
        ENT["Entries, EntryGroups<br/>& Business Glossaries"]
        INS["DataDocumentationSpec<br/>& schema-join EntryLinks"]
        SCAN["DataProfileSpec, GraphProfile<br/>& DataQualitySpec"]
        FEED["Metadata Change Feeds<br/>(Pub/Sub Signature-Only)"]
        EXP["metadataJobs EXPORT<br/>(Hive-Partitioned JSONL)"]
    end

    subgraph Graph["Lineage & MCP Access"]
        LIN["Data Lineage Graph<br/>(OpenLineage v1 API)"]
        MCP["3 Hosted Remote MCPs<br/>+ FQN Fail-Closed Guard"]
    end

    subgraph Protect["SDP & Safety Enforcement"]
        PROF["SDP Data Profiles<br/>& Risk Scores"]
        POL["Policy Tags, DataPolicy v2<br/>& Compute Delegation"]
        GATE["DLP v2 De-Identify -><br/>Regional Model Armor"]
    end

    GCS --> ENT
    BQ --> ENT
    IRC --> ENT
    EXT --> ENT
    ENT --> INS --> FEED
    ENT --> SCAN --> EXP
    BQ --> LIN
    IRC --> LIN
    LIN --> MCP
    ENT --> MCP
    GCS --> PROF
    BQ --> PROF
    EXT --> PROF
    PROF --> POL --> GATE
```

## 3. Metadata Architecture, Glossaries, Insights & Change Feeds (`04.1`)

### 3.1 Catalog Metamodel & Automated Discovery

Knowledge Catalog models every governed object as an **Entry** inside an **EntryGroup** typed by an **EntryType** and decorated with strongly typed **Aspects** (instances of reusable JSON-schema **AspectTypes**). System-managed entry groups such as `@bigquery` and `@biglake` populate automatically, while custom entry groups host third-party imports (dbt, Databricks Unity Catalog, SAP BDC, and custom Spark connectors).

Automated Cloud Storage discovery scans customer buckets in `us-central1`, inferring schemas over structured files (Parquet, Avro, CSV) to register **BigLake external tables** and indexing unstructured binaries (PDFs, images, audio, invoices) as **BigLake object tables**. Once registered, every file inherits BigQuery IAM, row-level security, column-level security, and catalog searchability without copying data.

### 3.2 Business Glossaries & Managed Connectivity

Business Glossaries decouple business vocabulary (for example, *Net Recognized Revenue* or *Active Enterprise Account*) from physical column names (`rev_net_usd_v2`). Teams synchronize glossaries and term-to-column relationships (`definition`, `related`, `synonym` `EntryLinks`) through two production workflows:

- **Managed JSON Bulk Import (`metadataJobs`):** Submits an asynchronous `IMPORT` job (`projects.locations.metadataJobs.create`) with `entry_sync_mode: "FULL"` and `aspect_sync_mode: "INCREMENTAL"` against validated JSONL bundles staged in GCS.
- **Google Sheets Round-Trip Utilities:** Uses open-source `dataplex-labs` Python scripts (`glossary-export.py`, `entrylinks-export.py`, `glossary_import.py`, and entry-link import) so non-engineering data stewards edit definitions in familiar spreadsheets before PR review and bulk ingestion.

Managed Connectivity extends the same metamodel across external ecosystems:

| External Source | Ingestion Mechanism | Imported Artifacts | Explicit Boundaries |
| :--- | :--- | :--- | :--- |
| **dbt Core / dbt Cloud & MetricFlow** | `gcloud alpha dataplex dbt metadata-jobs create` or `metadataJobs` `IMPORT` over `manifest.json`, `catalog.json`, `run_results.json`, `sources.json` | Models, MetricFlow semantic models & metrics, tests, source freshness, exposures, `reference` and `schema-join` links | Requires valid dbt build artifacts generated in CI/CD |
| **Databricks Unity Catalog** | BigQuery Data Transfer Service (`dataSourceId: "databricks_unity"`) targeting `metadataDestination.dataplexConfiguration.entryGroup` | Metastores, catalogs, schemas, Delta/external/streaming/online/feature/Iceberg REST tables, views, volumes, functions, procedures (GCP, AWS, Azure) | Lineage, Genie semantic tags, and auto-linking to Lakehouse Iceberg REST entries are not imported |
| **SAP Business Data Cloud (BDC)** | SAP Core Schema Notation (CSN) metadata import | SAP business entities, descriptions, associations, and primary keys grounding AI agents | Pair with same-region WIF sharing covered in Module `07` |
| **Custom Sources** | Containerized PySpark connectors on Managed Service for Apache Spark orchestrated via Cloud Workflows | Custom `EntryType` instances exported as JSONL to GCS and imported via `metadataJobs` | Validate schema compatibility against immutable `AspectType` templates |

### 3.3 AI Data Insights (`DataDocumentationSpec`) & `schema-join` Relationships

[Knowledge Catalog Data Insights for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support) runs as a `DATA_DOCUMENTATION` `DataScan` configured via `DataDocumentationSpec`. In `google-cloud-dataplex` `2.22.0`, `DataDocumentationSpec` exposes `catalog_publishing_enabled` and `generation_scopes` (`ALL`, `TABLE_AND_COLUMN_DESCRIPTIONS`, `SQL_QUERIES`, `BUSINESS_GLOSSARY_TERM_ASSOCIATIONS`; REST adds `sqlDialect` defaulting to Google SQL). It supports Apache Iceberg, Apache Hive, and SAP BDC tables (GA for descriptions, relationship graphs, and sample SQL queries) in two execution modes:

- **Generate and publish:** Persists AI-generated `overview` descriptions, `schemaRelationships`, and vetted starter queries as editable catalog aspects across the organization.
- **Generate without publishing:** Runs ad-hoc exploratory analysis without polluting shared catalog entries.

Separately, **automatic data relationship discovery (`data-relationships`)** identifies `JOIN` keys across BigQuery tables and views using continuously sampled historical query logs and on-demand LLM schema/overlap inspection. Discovered joins are stored as `EntryLinks` carrying the `dataplex-types.global.schema-join` aspect and resolved through `LookupEntryLinks` or `LookupContext` (up to `10` resources per call). Automated scans enforce strict override precedence:

```text
USER  >  TABLE_CONSTRAINTS  >  QUERY_HISTORY  >  AGENT
```

Marking steward-curated joins with `userManaged: true` or `inferenceSource: "USER"` prevents automated scans from overwriting verified business joins.

### 3.4 Metadata Change Feeds & Operational Fan-Out Sizing

**Metadata Change Feeds** (`projects.locations.metadataFeeds`) emit near-real-time `CREATE`, `UPDATE`, and `DELETE` events for entries and aspects to a Pub/Sub topic (`pubsubTopic`). Feeds scope by `organizationLevel`, `projects`, or `entryGroups` and filter by `entryTypes`, `aspectTypes`, and `changeTypes`. Four operational invariants govern every subscriber:

1. **Activation latency:** Newly created or modified feeds take up to **10 minutes** to activate.
2. **Signature-only payloads:** Events carry identifiers and changed aspect keys—not full aspect bodies—so consumers must call `entries.get` to hydrate current state (keeping Pub/Sub messages small and honoring caller IAM at read time).
3. **At-least-once, unordered delivery:** Subscribers must deduplicate by `(entry_name, update_time)` or hash signature and design idempotent state transitions (see [Hashing & Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)).
4. **Excluded system noise:** Generic storage-level aspects are excluded automatically.

To size Catalog API read quotas for a Pub/Sub subscriber that receives $\lambda$ change events per second with duplicate delivery fraction $d$ and hydration filter selectivity $s \in (0, 1]$, compute expected `entries.get` RPC rate:

$$R_{\text{fetch}} = \lambda \cdot (1 + d) \cdot s$$

```python
lam, dup_rate, selectivity = 40.0, 0.05, 0.35  # events/s, 5% redelivery, 35% match filter
r_fetch = lam * (1.0 + dup_rate) * selectivity  # 14.7 entries.get RPCs/s
```

## 4. Profiling, Unstructured `GraphProfile`, Auto-DQ & Governance-as-Code (`04.2`)

### 4.1 Structured Profiling & REST-Only `UnstructuredDataProfileSpec`

Serverless **Data Profiling** (`DataProfileSpec`) computes null percentages, distinct ratios, min/max/mean/quartiles, and top-$N$ values into a `data-profile` aspect without provisioning clusters. It supports **`STANDARD`** (full statistical profile) and **`LIGHTWEIGHT`** (`PREVIEW` scope, low-cost rapid scan) modes plus custom execution identities so billing unifies under BigQuery while respecting row- and column-level policies.

When profiling a table using `sampling_percent`, estimating a binary attribute such as null rate $\hat{p}$ from $n$ sampled rows yields binomial standard error:

$$\text{SE}(\hat{p}) = \sqrt{\frac{\hat{p}(1 - \hat{p})}{n}}$$

```python
import numpy as np

p_hat, n_rows = 0.04, 10_000
se = float(np.sqrt(p_hat * (1.0 - p_hat) / n_rows))  # ~0.00196 (0.20 percentage points)
```

For unstructured PDFs, support tickets, contracts, and images indexed by BigQuery object tables, **`UnstructuredDataProfileSpec`** (Public Preview) operates **via the Dataplex REST API only** (`DATA_SCAN_TYPE_UNSTRUCTURED_DATA_PROFILE` / `UNSTRUCTURED_DATA_PROFILE` on `projects.locations.dataScans.create`, or Cloud Storage discovery scans with `semanticInferenceEnabled: true`)—it is not exposed in `dataplex_v1` Python GAPIC classes. Configured with `graphProfilePublishingEnabled` (default `false`), `customizedPrompt`, and `globalEndpointEnabled`, Gemini extracts `NodeType` entities (with `primaryKeys`) and `EdgeType` relationships (with `ForeignKey` mappings), attaches a `dataplex-types.global.graph-profile` (`GraphProfile`) aspect to the object table entry, and accelerates SQL/pipeline extraction into structured Silver tables. Plan batch backfills around the **`140` scans/day** operational quota cap:

```python
import math

pending_object_tables, daily_cap = 350, 140
backfill_days = math.ceil(pending_object_tables / daily_cap)  # 3 days
```

### 4.2 Auto Data Quality Policy-as-Code & Metadata Enrichment Agents

**Auto Data Quality** (`DataQualitySpec`) evaluates declarative rules (`nonNullExpectation`, `rangeExpectation`, `setExpectation`, `regexExpectation`, `uniquenessExpectation`, `rowConditionExpectation`, `tableConditionExpectation`, and `sqlAssertion`) across dimensions (`COMPLETENESS`, `VALIDITY`, `UNIQUENESS`, `INTEGRITY`, `CONSISTENCY`, `ACCURACY`). Storing `DataScan` YAML in Git, validating via PR checks, deploying through Terraform, publishing results to BigQuery (`post_scan_actions.bigquery_export`), and routing failures to Pub/Sub turns quality gates into versioned engineering contracts.

To eliminate blank table descriptions at scale, the **`build-agent-to-enrich-metadata`** pattern (based on `GoogleCloudPlatform/knowledge-catalog` `samples/enrichment`) separates AI drafting from human-approved catalog mutation using canonical **`gemini-3.8-flash`** routed to `"global"`:

1. **Snapshot (`enrichment.download`):** Export current BigQuery and Iceberg entry metadata to local Markdown files.
2. **Enrich (`enrichment.enrich`):** Run an ADK agent consulting internal wikis, dbt docs, or SOPs via MCP to draft enriched column and table descriptions.
3. **Review (`git diff --no-index`):** Inspect exact line-by-line diffs in pull requests before mutating shared metadata.
4. **Publish (`src.enrichment.publish`):** Push approved `overview` aspects via `UpdateEntry` (or preview `changeRequests` workflows).

### 4.3 Custom Organization Policy Constraints & Hive-Partitioned Export

Two CEL-based custom organization policy families prevent governance drift on `CREATE` and `UPDATE` (up to **`20` custom constraints per resource type**):

- **`dataplex-custom-constraints`:** Governs `AspectType`, `EntryType`, `EntryGroup`, `DataScan`, and `MetadataJob`—for example, enforcing that every production `DataScan` enables `catalogPublishingEnabled == true` or exports results to a central audit dataset.
- **`lineage-custom-constraints`:** Governs `datalineage.googleapis.com/Process` (`resource.name`, `displayName`, `origin.name`, `origin.sourceType`), enforced during `CreateProcess`, `UpdateProcess`, and `ProcessOpenLineageRunEvent` (`Run` and `LineageEvent` resources are not constraint targets).

For BI analytics over catalog coverage, compliance evidence, or cold archival, **`export-metadata`** (`projects.locations.metadataJobs` with `type: "EXPORT"`) writes organization-, project-, or entry-group-scoped entries and aspects to Cloud Storage within the same VPC Service Controls perimeter as BigQuery-compatible Hive-partitioned `.jsonl` files (`year=YYYY/month=MM/day=DD/.../1.jsonl`, capped at **`1,000,000` entries per file**).

## 5. OpenLineage, 3 Hosted Remote MCP Endpoints & Break-It #7 (`04.3`)

### 5.1 Automated Lineage, OpenLineage API & Multi-Region Impact Analysis

Data Lineage (`datalineage.googleapis.com`) automatically captures SQL transformations inside BigQuery (CTAS, `INSERT`, `MERGE`, `COPY`, views) and job runs across Managed Service for Apache Spark, Dataflow, and Cloud Composer. External orchestrators (dbt, Airflow, custom Python micro-ETL, Flink, Trino) publish standard OpenLineage `START` / `COMPLETE` / `FAIL` JSON payloads to:

```text
POST https://datalineage.googleapis.com/v1/projects/{project}/locations/{location}:processOpenLineageRunEvent
```

Because `google-cloud-datacatalog-lineage` is not bundled in our minimal JVM-free runtime, `lakehouse_lab.catalog_ops.search_lineage_rest()` uses `google.auth.transport.requests.AuthorizedSession` with explicit `x-goog-user-project` attribution against `projects/{project}/locations/{location}:searchLinks`. Forward breadth-first traversal (BFS) over the directed lineage graph $G = (V, E)$ computes downstream blast radius and traces PII propagation across Bronze, Silver, Gold, and regional boundaries in linear time $O(\lvert V \rvert + \lvert E \rvert)$:

$$B(u) = \lvert \text{Reach}^+(u) \rvert = \lvert \lbrace v \in V \setminus \lbrace u \rbrace : u \rightsquigarrow v \rbrace \rvert$$

### 5.2 Three Knowledge Catalog Remote MCP Endpoints

AI agents and developer tools connect to Google-managed Remote Model Context Protocol (MCP) endpoints over HTTPS with OAuth/IAM Agent Identity instead of scraping APIs manually:

| Remote MCP Endpoint | Primary Purpose | Core Read / Tool Operations |
| :--- | :--- | :--- |
| **`dataplex.googleapis.com/mcp`** (`dataplex/mcp`) | Catalog search, entry hydration, and LLM-ready context assembly | Search entries, lookup entries/aspects, `lookup_context` (soft `context_budget`, up to `10` resources in YAML/JSON/XML) |
| **`dataplex.googleapis.com/mcp/data-products`** (`dataplex/mcp/data-products`) | Curated Data Product discovery and governed consumption | List/get certified `DataProducts`, inspect `DataAssets`, contracts, and `AccessGroups` |
| **`datalineage.googleapis.com/mcp`** (`datalineage/mcp`) | Graph provenance and impact-analysis queries | `search_lineage` upstream root-cause and downstream blast-radius inspection |

### 5.3 Break-It #7 Forensics: `INFORMATION_SCHEMA` Crash & `UpdateEntryLink` `PATCH` Trap

Two subtle production failures hit Knowledge Catalog integrations repeatedly:

1. **`INFORMATION_SCHEMA` Lookup Crash:** When an SQL analyzer parses query references such as `my-proj.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS` and naively passes the FQN to `CatalogServiceClient.get_entry()`, Knowledge Catalog does not index virtual `INFORMATION_SCHEMA` views as standard entries—often triggering `PermissionDenied: projects/<dataset> not found` (or misparsed segment errors) and crashing an agent loop. **Permanent fix:** Call `lakehouse_lab.catalog_ops.validate_dataplex_fqn(fqn)` strictly before every `get_entry()` or `searchLinks` call so any `information_schema` segment, `..` traversal, URL scheme, or cross-project mismatch fails closed with zero remote RPC.
2. **`UpdateEntryLink` `PATCH` Full-Replace Trap:** Calling `UpdateEntryLink` (`PATCH`) on a `dataplex-types.global.schema-join` aspect **replaces the entire aspect payload without merging existing join columns**. A pipeline that patches one newly discovered join `(orders.shipment_id = shipments.shipment_id)` silently wipes steward-verified `(orders.customer_id = customers.customer_id)` and breaks Conversational Analytics SQL generation. **Permanent fix:** Always execute read-modify-write (`GetEntryLink`/`LookupEntryLinks` -> deduplicated union respecting `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` precedence -> preserve `userManaged: true` -> `UpdateEntryLink`).

```mermaid
sequenceDiagram
    participant Caller as "Agent / Sync Job"
    participant Guard as "validate_dataplex_fqn"
    participant KC as "Knowledge Catalog API"
    Caller->>Guard: "proj.ds.INFORMATION_SCHEMA.COLUMNS"
    Guard-->>Caller: "(False, excluded from get_entry) - 0 RPCs"
    Caller->>KC: "LookupEntryLinks (read current schema-join)"
    KC-->>Caller: "Existing USER-managed join + constraints"
    Note over Caller: "Merge new join & preserve USER precedence"
    Caller->>KC: "UpdateEntryLink PATCH (full merged list)"
    KC-->>Caller: "200 OK - zero wiped joins"
```

## 6. Sensitive Data Protection, `DataPolicy` v2, Compute Delegation & Break-It #8 (`04.4`)

### 6.1 Multi-Cloud & AI Continuous Discovery

**Sensitive Data Protection (SDP / Cloud DLP)** continuously profiles assets at organization, folder, or project scope, scoring detected infoTypes, sensitivity, and data risk:

- **BigQuery & BigLake:** Generates project, dataset, table, and column profiles; attaches sensitivity tags for conditional IAM; exports profiles to BigQuery, Security Command Center (flagging `SENSITIVE_DATA_CMEK_DISABLED` or public exposure), Knowledge Catalog (`sensitive-data-protection-profile` aspect), or Pub/Sub.
- **Cloud Storage:** Produces bucket-level file store data profiles covering structured and unstructured blobs.
- **Vertex AI Datasets & Tuning Jobs:** Scans GCS- and BigQuery-backed ML training and tuning datasets so raw PII/PHI never enters fine-tuned weights undetected.
- **Amazon S3 (with Security Command Center Enterprise):** Heuristically samples S3 buckets (typically up to **`30 GB` per bucket**) for borderless multi-cloud visibility.

For an S3 bucket of size $S$ GB containing fraction $p_{\text{pii}}$ of files with rare PII, the sampled fraction is $f_s = \min(1, 30 / S)$, and sampling $n$ independent objects detects at least one PII object with probability:

$$P(\text{detect}) = 1 - (1 - p_{\text{pii}})^n$$

### 6.2 `DataPolicy` v2 Dynamic Masking, Deterministic Encryption & Compute Delegation

BigQuery combines regional **Policy Tags** (or `purpose=DATA_GOVERNANCE` Resource Manager tags, `1` per column, up to `1,000` unique tags per table) with **`DataPolicy` v2** dynamic data masking rules evaluated at query time (`SHA256`, `ALWAYS_NULL`, `DEFAULT_MASKING_VALUE`, `FIRST_FOUR_CHARACTERS`, `LAST_FOUR_CHARACTERS`, `EMAIL_MASK`, `DATE_YEAR_MASK`, `RANDOM_HASH`, or custom UDF routines). Up to `9` data policies can bind to a single policy tag under a strict precedence hierarchy. Raw values require `roles/datacatalog.categoryFineGrainedReader`; masked values use `roles/bigquerydatapolicy.maskedReader` or Data Policy API v2's inline `grantees` list.

When downstream pipelines must join on protected identifiers across engines without exposing cleartext, BigQuery SQL provides native Cloud KMS-backed AES-SIV functions interoperable with Cloud DLP: **`DLP_DETERMINISTIC_ENCRYPT`**, **`DLP_DETERMINISTIC_DECRYPT`**, and **`DLP_KEY_CHAIN`**.

How do non-BigQuery engines honor the exact same masking without duplicating policies? Through **compute delegation**: for BigQuery-managed Apache Iceberg tables in Cloud Storage, Knowledge Catalog decouples bucket IAM behind a Cloud resource connection, and external engines such as **Managed Service for Apache Spark** read through the Spark-BigQuery Connector (`.format("bigquery")`) backed by the **BigQuery Storage Read API**. Unprivileged users see identical masked or `NULL` outputs in both BigQuery SQL and Spark.

Finally, when governed table rows feed LLM prompts or agent responses, `lakehouse_lab.safety.screen_text_dlp_then_model_armor()` enforces **Cloud DLP v2 de-identification strictly before Regional Model Armor** (`modelarmor.us-central1.rep.googleapis.com`), targeting only workshop-scoped templates and **never modifying project-wide Model Armor floor settings**.

### 6.3 Break-It #8 Forensics: Cross-Location Policy Tag Replication Gap

Policy tag taxonomies are **strictly regional** resources scoped to a single Google Cloud organization. To protect mirrored tables in a DR or secondary region (for example, `us-central1` -> `us-east4`), administrators call:

```text
POST https://datacatalog.googleapis.com/v1/projects/{project}/locations/{target_location}/taxonomies:import
```

(requiring `roles/datacatalog.categoryAdmin`). While `taxonomies:import` preserves exact taxonomy and policy tag IDs across regions, **it copies ONLY taxonomy definitions—it does NOT replicate IAM bindings (`categoryFineGrainedReader` / `maskedReader`) or column-to-tag attachments**, and later edits do not sync automatically. Deploying a secondary region without IaC IAM re-application produces either total analyst lockout (fail-closed missing `categoryFineGrainedReader` / `maskedReader`) or unprotected cleartext columns (missing column tag attachment). Schedule idempotent `taxonomies:import` via Cloud Scheduler or Terraform alongside explicit per-region IAM and `DataPolicy` v2 reconciliation, and compare source vs. target IAM policies continuously.

## 7. Seven-Dimension Trade-Off Summary

| Governance Pattern | Latency | Duplication | Operational Overhead | Recommended Placement |
| :--- | :--- | :--- | :--- | :--- |
| **Passive Wiki / Manual Docs** | Weeks stale | High | High steward toil | Avoid except for executive strategy narratives |
| **Logical Knowledge Catalog + `DataDocumentationSpec` + Enrichment Agent** | Minutes–hours | Zero | Low (PR diff approval) | Default across all Medallion tiers (`Bronze`/`Silver`/`Gold`) |
| **Physical De-Identified Copy vs. Dynamic `DataPolicy` v2 Masking** | Query-time (`DataPolicy`) vs. batch copy | Zero (`DataPolicy`) vs. `2x` (`Copy`) | Low (`DataPolicy`) | Prefer `DataPolicy` v2 + compute delegation inside org; materialized crypto/DP for external egress |
| **Single-Region vs. Replicated Policy Tags (`taxonomies:import`)** | On-demand / scheduled sync | Metadata only | Medium (must sync IAM) | Mandatory for multi-region DR; always couple with Terraform IAM & column-tag parity audits |

## 8. Review Questions & Worked Answers

1. **Why do Metadata Change Feeds emit signature-only Pub/Sub messages instead of full aspect JSON payloads?**
   - *Answer:* Signature-only events keep messages under Pub/Sub payload caps, avoid broadcasting sensitive metadata to broad Pub/Sub subscribers who lack per-entry IAM permissions, and ensure consumers read the latest strongly consistent aspect snapshot via `entries.get` even when deliveries arrive out of order or at least once.
2. **A teammate runs `dataplex_v1.UnstructuredDataProfileSpec()` in Python and hits `AttributeError`. Why, and what quota must they plan for?**
   - *Answer:* `UnstructuredDataProfileSpec` (Public Preview, generating `GraphProfile` aspects over BigQuery object tables) is exposed via the **Dataplex REST API only** (`AuthorizedSession` `POST` to `projects.locations.dataScans.create`), not in `google-cloud-dataplex` `2.22.0` GAPIC classes. Batch planning must respect the **`140` scans/day** cap.
3. **Why did a nightly automated join-sync job erase three manually verified `schema-join` links between `orders` and `customers`?**
   - *Answer:* `UpdateEntryLink` (`PATCH`) performs a **full replace** on the `dataplex-types.global.schema-join` aspect without merging pre-existing joins. The job must read existing links first, merge keeping `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` precedence (`userManaged: true`), and then patch the merged list.
4. **After calling `taxonomies:import` to replicate a `us-central1` PII taxonomy into `us-east4`, why can authorized finance analysts no longer query the `us-east4` replica table?**
   - *Answer:* `taxonomies:import` preserves taxonomy and policy tag IDs but does **not** sync IAM role bindings (`roles/datacatalog.categoryFineGrainedReader`, `roles/bigquerydatapolicy.maskedReader`) or `DataPolicy` v2 rules. Reconcile IAM bindings and column attachments in `us-east4` via Terraform or automated post-import verification.
5. **Why must Cloud DLP v2 run strictly before Regional Model Armor when screening analytical agent payloads?**
   - *Answer:* Running DLP first ensures raw PII (emails, SSNs, payment numbers) is redacted/tokenized before prompt-injection and content-safety inspection sees or logs payload text, preventing sensitive data leakage into safety audit trails and enforcing least-exposure defense in depth.

## 9. Official Documentation References

- [Knowledge Catalog Data Insights for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)
- [Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary)
- [Metadata Change Feeds Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [Data Profiling Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview)
- [Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview)
- [Policy-as-Code Data Quality Workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow)
- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Data Lineage MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp)
- [Data Lineage `search_lineage` MCP Tool](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage)
- [Sensitive Data Protection Data Profiles](https://docs.cloud.google.com/sensitive-data-protection/docs/data-profiles)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Model Armor Prompt & Response Sanitization](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
