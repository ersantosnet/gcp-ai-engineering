# ADR 04 — Knowledge Catalog Governance, OpenLineage, Remote MCP & SDP Control Plane

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (Production Reference Architecture — Module `04`)
**Date:** `2026-11-26`
**Scope:** [`04_knowledge_catalog_governance_quality_and_lineage/`](../04_knowledge_catalog_governance_quality_and_lineage/README.md) · [Lecture 04](../lectures/04_knowledge_catalog_governance_quality_and_lineage.md)
**Navigation:** [Architectures Hub](./README.md) · [Blueprint 00](./00_gold_standard_workshop_blueprint.md) · [References Hub](../references/README.md)

## 1. Context & Problem Statement

Enterprise Google Cloud Lakehouse deployments span heterogeneous engines (BigQuery, Managed Service for Apache Spark, Dataflow, Flink, Trino), multi-format storage (BigQuery Capacitor, BigQuery-managed Iceberg, Lakehouse Iceberg REST `P.C.N.T`, Hive, GCS unstructured object tables), external analytics ecosystems (`dbt`, Databricks Unity Catalog, SAP BDC, Amazon S3), and autonomous AI agents (`gemini-3.8-flash`, `gemini-4-argon`).

Without a unified governance, lineage, and privacy control plane, four recurring failure modes undermine reliability and compliance:

1. **Metadata Rot & Siloed Documentation:** Manual wikis drift from production schemas within days, starving Conversational Analytics and AI agents of authoritative column definitions and valid join keys.
2. **Unchecked Quality & Unstructured Blind Spots:** Ad-hoc pipeline tests run inconsistently without central audit export, while PDF/image/contract buckets lack structured entity graphs (`GraphProfile`) and PII visibility.
3. **Fragile Lineage & Agent Lookup Failures:** AI agents querying Knowledge Catalog directly crash on virtual `INFORMATION_SCHEMA` views (`PermissionDenied`), while naive `UpdateEntryLink` `PATCH` jobs silently wipe steward-curated `schema-join` links.
4. **Cross-Engine & Cross-Region Privacy Gaps:** Masking policies drift between BigQuery SQL and Spark readers, replicated regional Policy Tag taxonomies lack synced IAM bindings (`taxonomies:import`), and raw PII reaches LLM safety filters if Model Armor runs before Cloud DLP v2.

## 2. Architectural Decision

We adopt **Knowledge Catalog** (`dataplex.googleapis.com` + `datalineage.googleapis.com`) paired with **Sensitive Data Protection (Cloud DLP v2)**, **BigQuery `DataPolicy` v2**, and **Regional Model Armor** (`modelarmor.us-central1.rep.googleapis.com`) as the single authoritative governance plane across all writable `us-central1` resources and borderless metadata imports:

1. **Unified Discovery, Bulk Glossaries & Event-Driven Sync (`04.1`):**
   - Enable automated GCS/BigLake discovery for structured external tables and unstructured object tables in `us-central1`.
   - Manage Business Glossaries via versioned JSONL `metadataJobs` (`IMPORT`, `entry_sync_mode: "FULL"`, `aspect_sync_mode: "INCREMENTAL"`) alongside `dataplex-labs` Google Sheets round-trip tools for stewards.
   - Standardize external metadata onboarding through Managed Connectivity (`dbt`/MetricFlow `metadataJobs`, BigQuery DTS `databricks_unity`, SAP CSN).
   - Enable `DataDocumentationSpec` (`DATA_DOCUMENTATION` `DataScan`, supported for Iceberg, Hive, and SAP BDC) in `generate-and-publish` mode for curated zones and `generate-without-publishing` mode for sandbox exploration.
   - Subscribe downstream automation to Pub/Sub **Metadata Change Feeds** (`projects.locations.metadataFeeds`) treating deliveries as signature-only, unordered, at-least-once notifications (`10`-minute activation SLA) hydrated via `entries.get`.
2. **Policy-as-Code Profiling, Auto-DQ, Human-in-the-Loop AI Enrichment & Org Guardrails (`04.2`):**
   - Run serverless `DataProfileSpec` (`STANDARD` on Silver/Gold, `LIGHTWEIGHT` on Bronze) and `DataQualitySpec` rules declared in Git and exported to a central BigQuery audit dataset.
   - Invoke `UnstructuredDataProfileSpec` (`GraphProfile`) strictly via `AuthorizedSession` REST (with `x-goog-user-project`) paced below the `140` scans/day operational cap.
   - Adopt the `build-agent-to-enrich-metadata` pattern (`download` -> ADK `gemini-3.8-flash` `global` `enrich` -> `git diff` PR gate -> `publish`) so no LLM overwrites production catalog descriptions without human review.
   - Enforce CEL custom organization policy constraints on `dataplex` resources (`AspectType`, `EntryType`, `EntryGroup`, `DataScan`, `MetadataJob`) and `datalineage.googleapis.com/Process` (within the `20` constraints/resource-type limit).
   - Schedule `export-metadata` (`metadataJobs` `EXPORT`) to Hive-partitioned GCS `.jsonl` (`<= 1,000,000` entries/file) inside the same VPC Service Controls perimeter for historical compliance audits.
3. **OpenLineage REST, Hosted Remote MCP Fleet & Mandatory Read/Write Guards (`04.3`):**
   - Emit OpenLineage events from non-native orchestrators via `processOpenLineageRunEvent` and query lineage via `AuthorizedSession` REST (`lakehouse_lab.catalog_ops.search_lineage_rest()`) with caller `x-goog-user-project` attribution—keeping the Python runtime lean and JVM-free.
   - Expose read-only governance context to agents via the three hosted Remote MCP servers: `dataplex/mcp`, `dataplex/mcp/data-products`, and `datalineage/mcp` (`search_lineage`).
   - Require `validate_dataplex_fqn()` (fail-closed rejection of `INFORMATION_SCHEMA`, traversal, URL schemes, and cross-project mismatches) ahead of every `get_entry()` and `searchLinks` call.
   - Require read-modify-write merging on every `UpdateEntryLink` (`PATCH`) touching `dataplex-types.global.schema-join`, strictly honoring `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` precedence and preserving `userManaged: true`.
4. **Multi-Cloud SDP, `DataPolicy` v2, Compute Delegation & Ordered Safety Gate (`04.4`):**
   - Run continuous SDP Discovery across BigQuery/BigLake, GCS, Vertex AI datasets/tuning jobs, and Amazon S3 (SCC Enterprise heuristic sampling up to `30 GB`/bucket), publishing findings to Security Command Center and Knowledge Catalog aspects.
   - Enforce dynamic column masking in place via `DataPolicy` v2 bound to regional Policy Tags (or `purpose=DATA_GOVERNANCE` tags), use `DLP_DETERMINISTIC_ENCRYPT` (Cloud KMS-wrapped AES-SIV) for privacy-preserving joins, and route Spark reads of protected BigQuery-managed Iceberg tables through the Spark-BigQuery Connector (compute delegation over BigQuery Storage Read API).
   - Pair every cross-location Policy Tag replication (`taxonomies:import`) with automated Terraform/API reconciliation of IAM bindings (`categoryFineGrainedReader`, `maskedReader`), `DataPolicy` v2 rules, and column attachments.
   - Enforce **Cloud DLP v2 strictly before Regional Model Armor** (`lakehouse_lab.safety.screen_text_dlp_then_model_armor()`) using template-level regional calls only—never altering project-wide Model Armor floor settings.

## 3. System Topology

```mermaid
flowchart TB
    subgraph Producers["Data & Metadata Producers"]
        BQ["BigQuery & Managed Iceberg<br/>(us-central1)"]
        GCS["GCS HNS & Object Tables<br/>(us-central1)"]
        EXT["dbt / Unity / SAP BDC /<br/>Vertex AI / Amazon S3"]
        ORCH["External Pipelines<br/>(OpenLineage JSON)"]
    end

    subgraph Control["Knowledge Catalog Control Plane"]
        CAT["Catalog Entries, Aspects<br/>& Business Glossaries"]
        INS["DataDocumentationSpec &<br/>schema-join (RMW Guard)"]
        SCAN["DataProfile / Auto-DQ &<br/>REST Unstructured GraphProfile"]
        ORG["CEL Custom Org Policies<br/>(dataplex + lineage Process)"]
        FEED["Metadata Change Feeds<br/>(Pub/Sub -> entries.get)"]
        EXPORT["Hive JSONL Export<br/>(1M entries/file, VPC-SC)"]
    end

    subgraph Access["Lineage, MCP & Safety Plane"]
        LIN["Data Lineage API<br/>(AuthorizedSession REST)"]
        FQN["Fail-Closed FQN Guard<br/>(Blocks INFORMATION_SCHEMA)"]
        MCP["3 Hosted Remote MCPs<br/>(dataplex, data-products, lineage)"]
        SDP["SDP Discovery &<br/>Regional Policy Tags + IAM Sync"]
        DLPMA["Cloud DLP v2 -> Regional<br/>Model Armor (No Floor Edits)"]
    end

    BQ --> CAT
    GCS --> CAT
    EXT --> CAT
    CAT --> INS --> FEED
    BQ --> SCAN --> EXPORT
    GCS --> SCAN
    ORG -. "CREATE / UPDATE" .-> Control
    ORG -. "Process only" .-> LIN
    ORCH --> LIN
    BQ --> LIN
    FQN --> CAT
    FQN --> LIN
    CAT --> MCP
    LIN --> MCP
    BQ --> SDP
    GCS --> SDP
    EXT --> SDP
    SDP --> DLPMA
```

## 4. Considered Alternatives & Rejection Rationale

| Alternative | Strengths | Why Rejected as Primary Standard |
| :--- | :--- | :--- |
| **Self-Hosted Open-Source Catalog (e.g., standalone metadata DB + custom crawlers)** | Vendor-neutral UI customization | Requires dedicated cluster operations, duplicates IAM/VPC-SC policies, lacks native `DataPolicy` v2 / SDP / Knowledge Studio `lookupContext` / hosted Remote MCP integration. |
| **Materialized Physical Masked Copies per Persona** | Simple reader IAM on copied datasets | Causes `2x`–`4x` storage amplification, introduces replication lag, complicates GDPR deletion across copies, and diverges from Spark compute delegation. Retained only for external partner egress lacking clean-room access. |
| **Unreviewed Direct LLM Catalog Auto-Publishing** | Fastest initial backfill | Risks hallucinated business definitions and subtle metric corruption in Conversational Analytics. `build-agent-to-enrich-metadata` PR diffs keep humans in the approval loop. |
| **Model Armor Before Cloud DLP v2 (or Project Floor Mutation)** | Single-step safety call | Exposes raw PII to Model Armor logs/traces prior to de-identification; mutating project-wide `FloorSetting` introduces blast radius across unrelated workloads sharing the GCP project. |
| **Direct `PATCH` on `schema-join` `EntryLinks`** | One fewer HTTP read | Silently wipes pre-existing joins due to full-replace semantics on `UpdateEntryLink`. |

## 5. Seven-Dimension Placement & Capacity Invariants

| Resource / Mechanism | Hard Limit or Operational Invariant | Verification Control |
| :--- | :--- | :--- |
| **Metadata Change Feeds** | Up to `10` min activation; signature-only payload; at-least-once, unordered; excludes generic storage aspects | Idempotent consumer deduplication + `entries.get` hydration |
| **`UnstructuredDataProfileSpec`** | Public Preview; REST API only (absent in `dataplex_v1` `2.22.0` GAPIC); `140` scans/day cap; `graphProfilePublishingEnabled` default `false` | REST `AuthorizedSession` with `x-goog-user-project` + daily pacing |
| **`LookupContext` / `data-relationships`** | Up to `10` resources per batch; precedence `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`; `UpdateEntryLink` full-replace | Read-modify-write merge helper preserving `userManaged: true` |
| **Custom Org Policy Constraints** | Up to `20` constraints per resource type; `CREATE`/`UPDATE` only; Lineage supports `Process` only (no `Run`/`LineageEvent`) | Dry-run org policy check before enforced rollout |
| **`export-metadata` (`EXPORT`)** | Hive-partitioned `.jsonl` (`year=/month=/day=`); max `1,000,000` entries/file; GCS bucket must share VPC-SC perimeter | Perimeter placement check + BigQuery external-table schema audit |
| **SDP Amazon S3 Discovery** | Requires SCC Enterprise; heuristic sampling up to `30 GB` per bucket | Sampling coverage check; escalate deep inspection for critical buckets |
| **Policy Tags & `DataPolicy` v2** | Regional & single-org; max `9` data policies per policy tag; `1` data governance tag/column (max `1,000` unique/table); `taxonomies:import` omits IAM & column bindings | Post-import IAM parity diff comparing source and target regions |
| **BigQuery Query & Safety Guards** | `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor); `10 MiB`/table billing floor; DLP strictly before Model Armor (`us-central1`) | `lakehouse_lab.sql_runner` + `lakehouse_lab.safety` unit tests |

## 6. Security, IAM & VPC Service Controls Invariants

1. **VPC Service Controls Dual-Listing:** When placing Knowledge Catalog inside a VPC-SC perimeter, include `bigquery.googleapis.com` and `storage.googleapis.com` in **both** *restricted services* and *VPC accessible services* to avoid internal scan pathway denials. Metadata export buckets must reside inside the same perimeter.
2. **Least-Privilege Roles:**
   - Glossary & catalog stewards: `roles/dataplex.catalogViewer` / `roles/dataplex.catalogEditor` (never project Owner).
   - Data scans & quality pipelines: `roles/dataplex.dataScanEditor` with dedicated custom execution service account so BigQuery row/column policies apply.
   - Policy tag replication: `roles/datacatalog.categoryAdmin` isolated to CI/CD or scheduled sync identity.
   - Fine-grained column readers: `roles/datacatalog.categoryFineGrainedReader` (raw) vs. `roles/bigquerydatapolicy.maskedReader` or Data Policy v2 `grantees` (masked).
3. **No Static Keys & Caller Attribution:** All Python clients use Application Default Credentials (`ADC`) or IAM Agent Identity with `x-goog-user-project` on REST calls and `quota_project_id` on GAPIC `ClientOptions`.

## 7. Consequences & Operational Runbooks

- **Positive:** Single metadata, quality, lineage, and masking plane across BigQuery, Iceberg, Hive, Spark, and AI agents; zero duplicate storage for role-based masking; deterministic protection against `INFORMATION_SCHEMA` crashes, `schema-join` wipes, and cross-region policy tag drift.
- **Trade-Offs Accepted:** Extra `entries.get` RPCs for Metadata Change Feed hydration; explicit read-modify-write on `schema-join` updates; REST-only transport for `UnstructuredDataProfileSpec` and Data Lineage (`AuthorizedSession`) until GAPIC parity lands; automated IAM reconciliation after every `taxonomies:import`.
- **Verification:** Validated via Module `04` lessons (`04.1`–`04.4`), Break-It `#7` (`04.3`) and `#8` (`04.4`), offline `sql_guard` / `bq_dry_run.py`, and `lakehouse_lab` contract tests.

## 8. Official Documentation Links

- [Knowledge Catalog Data Insights for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)
- [Metadata Change Feeds Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Policy-as-Code Data Quality Workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow)
- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Data Lineage MCP Server Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp)
- [Sensitive Data Protection Data Profiles](https://docs.cloud.google.com/sensitive-data-protection/docs/data-profiles)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
