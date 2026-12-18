# Lecture 05 — Google Cloud Knowledge Catalog Integration, Sync & Hosted MCP

**Module:** [05 — Knowledge Catalog Integration & Sync](../05_knowledge_catalog_integration_and_sync/README.md) · **Companion Labs:** `05.1`–`05.4` · **ADR:** [ADR-05](../architectures/05_adr_dual_path_knowledge_catalog_bridge.md) · **Cheatsheets:** [04 — Path A vs. Path B & IAM](../cheatsheets/04_knowledge_catalog_path_a_vs_path_b_and_iam.md) · [05 — Quotas, Remote MCP & CLI Preview](../cheatsheets/05_quotas_remote_mcp_and_cli_preview.md) · **Estimated Study Time:** 75 minutes

Git repositories make OKF v0.3 bundles portable and diffable, but enterprise fleets eventually need centralized IAM-trimmed discovery across thousands of tables, sub-second semantic search, token-budgeted context compression (`lookupContext`), cross-asset Business Glossaries, verified join contracts (`schema-join`), event-driven change notifications (`metadataFeeds`), and hosted MCP endpoints. **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)** supplies that enterprise layer. This chapter dissects **both** integration paths — **GA Path A** (`okf-retail-v03` + `okf-concept-v03`) and **Preview Path B** (`okf-retail-context-set` Context Sets) — along with compliance boundaries, IAM traps, verified quotas, bulk GCS JSONL `metadataJobs`, and Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools).

## Learning Objectives

After studying this chapter and completing Lessons `05.1` through `05.4`, you will be able to:

1. Architect GA Path A (`okf-retail-v03` + custom `okf-concept-v03` `AspectType`) versus Preview Path B (`okf-retail-context-set`, `type="context-set"`), enforcing exact AIP-122 naming, payload limits (`120 KB` `Aspect.data`, `100 KiB` `overview.content`), and the 5-control Preview compliance gate.
2. Execute idempotent bidirectional pure-Python `dataplex_v1` `push`/`pull`/`diff` with orphan detection, contrast per-file sync limits against the `1,500` write / `6,000` read req/min quotas, and safely preview `@google-cloud/kcmd` commands without package-collision risks.
3. Combine the retrieval triad (`searchEntries` -> `lookupContext` -> `entries.get(view=ALL)`), Business Glossaries (`5,000`/`200`/`3`), `schema-join` `EntryLink`s (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`), Data Products (`1,000`/`10`/`50`/`3`), async `@bigquery` lag retries, and IAM segregation rules.
4. Operate bulk GCS JSONL `metadataJobs` (with empty-file `FULL` wipe protection `F-08`), Pub/Sub `metadataFeeds` (`10 min` delay), `DATA_DOCUMENTATION` scans, non-transactional `changeRequests` (`<= 250` ops), `15`-tool hosted Remote MCP, and local MCP Toolbox `v0.31.0+` (`search_aspect_types`).

## First-Principles Mental Model

Git and Knowledge Catalog play complementary roles: **Git remains the versioned authoring source of truth** (PR reviews, commit history, CI validation), while **Knowledge Catalog acts as the live IAM-governed serving index** for agents, analysts, and BI tools.

```mermaid
flowchart LR
    GIT["Git Repo: OKF v0.3 Bundle (Source of Truth)"] --> GATE{"Compliance Gate: VPC-SC, CMEK, DRZ, AXT, or Assured Workloads?"}
    GATE -->|"Yes (Regulated) or Native v0.3"| PA["GA Path A: EntryGroup okf-retail-v03 + AspectType okf-concept-v03 (us-central1)"]
    GATE -->|"No (Exploratory Preview)"| MIG["okf_lab.migration (Lossless v0.3 <-> v0.2)"]
    MIG --> PB["Preview Path B: Context Set okf-retail-context-set (type=context-set)"]
    PA --> BULK["Bulk Scale: metadataJobs JSONL + Pub/Sub metadataFeeds + changeRequests"]
    PA & PB --> SERVE["Serving Triad: searchEntries -> lookupContext (<= 10) -> Hosted Remote MCP (15 Tools)"]
```

## Path A (GA) vs. Path B (Preview) Architecture & Mapping (`05.1`)

Two distinct integration paths exist in Google Cloud Knowledge Catalog today, and choosing the wrong one can break regulatory compliance or introduce version skew:

| Dimension | Path A — Custom `okf-concept-v03` `AspectType` (GA) | Path B — Managed Context Sets (Preview) |
| :--- | :--- | :--- |
| **Launch Stage** | Core Dataplex / Knowledge Catalog `v1` is **GA** (`requestBatchMetadataChange` is Preview). | **Preview** (launched November 24, 2026). |
| **OKF Version** | Native **OKF v0.3** (`okf-retail-v03` + `okf-concept-v03` anchored to `us-central1`). | **OKF v0.2** (`okf-retail-context-set`, `bundle/`, `_links.yaml`, tool-managed read-only `catalog.yaml`). |
| **Mapping Depth** | Carries all `7` upstream connector keys (`title`, `description`, `tags`, `resource`, `type`, `generated`, `sources`) **plus** v0.3 `verified`, `status`, `stale_after`, `superseded_by`, `x-*`, and derived `trust_tier`. | Stores progressive-disclosure `Document` and `Query Template` entries (`agents.md`, `assets/*`, `documents/concepts/*`, `documents/learnings/*`). |
| **Compliance Posture** | Inherits GA project controls (VPC-SC, CMEK, regional DRZ, AXT, Assured Workloads). | Preview Knowledge Studio & enrichment tasks **exclude** VPC-SC, CMEK, DRZ, **Access Transparency (AXT)**, and **Assured Workloads** (FedRAMP/CJIS/IL4-5/HIPAA). |

### Compliance Gate (`check_preview_compliance_gate`)

`okf_lab/catalog_bridge.py` encodes the compliance decision deterministically:

```python
from okf_lab.catalog_bridge import check_preview_compliance_gate

allowed, blockers = check_preview_compliance_gate(requires_vpc_sc=True, requires_cmek=True)
assert not allowed
assert blockers == ["vpc_sc", "cmek"]  # Must use GA Path A instead of Preview Path B
```

### Exact Payload Caps & AIP-122 Naming Nuances

- **`Aspect.data` size cap:** Maximum **`120 KB`** UTF-8 JSON per attached aspect, **except** system `schema` and `data-profile` aspects (`data-profile` is capped at **`1 MB`**).
- **`overview.content` size cap:** Maximum **`100 KiB`** for the concept Markdown body.
- **Entry labels (`tags`):** Upstream connectors map OKF `tags[]` to entry labels with value `"true"`, capped at **`128` characters** per label (only `"true"` labels are read back as tags).
- **Exact AIP-122 naming rules:** Our workshop standardizes on uniform hyphens (`okf-retail-v03`, `okf-concept-v03`, `okf-retail-context-set`), while documenting the precise API boundary: `entryGroupId` and `aspectTypeId` accept `[a-z0-9_-]` (both hyphens and underscores, 1–63 chars; system groups start with `@`), whereas `entryLinkId`, `dataProductId`, and `dataAssetId` are strictly **hyphens-only** (RFC-1034).

## Bidirectional Sync, `@google-cloud/kcmd` Safety & Knowledge Studio (`05.2`)

### Pure-Python `dataplex_v1` Sync vs. Upstream `toolbox/mdcode`

Upstream `connectors/gcp-knowledge-catalog.md` documents a Bun/TypeScript `kcmd` workflow (`toolbox/mdcode`) that maps 7 core keys, ignores non-`.md` assets, stores relative cross-links verbatim, and warns explicitly: *"Scale is untested beyond the 14-file demo. Push is per-file, and Dataplex enforces quotas."*

Workshop #14 implements an idempotent pure-Python Path A engine (`okf_lab/catalog_bridge.py`) runnable across all `5` notebook runtimes without Node.js or Bun:

- `map_okf_doc_to_catalog_entry()` / `map_catalog_entry_to_okf_doc()` perform lossless round-trip mapping while checking `120 KB` `Aspect.data` and `100 KiB` `overview.content` caps.
- `diff_bundle_vs_catalog()` computes `{"to_create", "to_update", "unchanged", "orphaned_remote"}` so renamed or deleted Git concepts are surfaced explicitly rather than silently lingering as stale remote entries.
- `push_bundle_to_catalog()` and `pull_bundle_from_catalog()` default to `dry_run=True` and target `cfg.entry_group_name` (`projects/{p}/locations/us-central1/entryGroups/okf-retail-v03`).

### Docs-Only `@google-cloud/kcmd` Preview & Supply-Chain Warning (`F-07`)

> [!WARNING]
> **Avoid Unscoped `kcmd` Package Collisions:** Google Cloud's Preview CLI is the scoped package **`@google-cloud/kcmd`**. Unscoped `kcmd` collides with unrelated community packages (notably the TypeScript Apache Kafka CLI `cengler/kcmd`). To eliminate supply-chain risk (`CWE-829`), `okf_lab.catalog_bridge.command_builder()` returns preview `argv` arrays (`executed: False`) and never invokes `subprocess` to run `npx`, `npm`, `node`, or `kcmd`.

### Knowledge Studio Enrichment Limits

When teams pair Context Sets with Knowledge Studio enrichment tasks (Preview), three hard operational bounds govern rollout:

- Up to **`500` total target resources** per enrichment task (and at most `1` enrichment task per context set).
- Up to **`100` `AgentTask` resources** per project per region.
- Auto-publish quality gates default to **confidence `>= 0.85`** (85%), **zero invalid proposals**, and evaluation-set accuracy drop **`<= 5` percentage points** (`5 pp`).

## Retrieval Triad, Glossaries, `schema-join`, Data Products & IAM Traps (`05.3`)

### The Enterprise Retrieval Triad

Agents consuming OKF entries from Knowledge Catalog follow a strict three-step narrowing funnel instead of querying `INFORMATION_SCHEMA`:

1. **`searchEntries`:** IAM-trimmed hybrid search capped at **`500` items** for keyword-only search (`semanticSearch=false`) and **`100` items** for semantic search (`semanticSearch=true`).
2. **`lookupContext` (`lookup_entry_context`):** Compresses **`1` to `10` entry resource names** (`MAX_LOOKUP_CONTEXT_RESOURCES = 10`) into `yaml` (default), `xml`, or `json` bounded by a soft `context_budget`.
3. **`entries.get(view=ALL)`:** Fetches full custom `okf-concept-v03` aspect fields for final trust-tier and attestation verification.

### Business Glossaries, `schema-join` & Data Products

| Construct | Hard Limits & Rules | Key Behavior |
| :--- | :--- | :--- |
| **Business Glossaries** | **`5,000`** terms · **`200`** categories · **`3`** nested levels (`120 KB` Overview, `1 KB` Description) | Linked to physical columns via `definition` `EntryLink`s; context set definitions take priority over glossary terms on conflict. |
| **`EntryLink` & `schema-join`** | Max **`1`** system aspect per link; no self-links (`source == target`) | `schema-join` merge precedence: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`**. |
| **Data Products** | **`1,000`** / project / region · **`10`** assets added per call · **`50`** max assets · **`3`** max access groups | Bundles data-plane tables/buckets with IAM access groups and `refresh-cadence` contracts; links to context sets via `additional_context`. |

### Critical IAM & Async `@bigquery` Break-It Traps

1. **No Entry-Level ACLs (`roles/viewer` Export Trap):** Knowledge Catalog enforces access control at the **`EntryGroup`** boundary, not per entry. Furthermore, project **`roles/viewer`** is a strict superset of `roles/dataplex.catalogViewer` that adds **`dataplex.entryGroups.export`**, enabling any project viewer to read and bulk-export every concept inside the group. Always isolate sensitive tiers in separate `EntryGroup`s.
2. **Context Set Creator Lock-In & `entryLinks.get` Trap:** The first `kcmd push` grants `roles/dataplex.contentAdmin` strictly to the creator; teammates and agents receive zero inherited read access from project Viewer or `catalogAdmin`. Worse, `roles/dataplex.contentUser` lacks `dataplex.entryLinks.get`, so read-only agents must be granted **`roles/dataplex.contentUser` + `roles/dataplex.catalogViewer`**. *(Note: `roles/dataplex.entryGroupOwner` and `roles/dataplex.entryOwner` are not deprecated overall, though their context-set permissions are scheduled for removal; our Terraform bans granting both.)*
3. **Async `@bigquery` Registration Lag:** Newly created BigQuery tables appear under `@bigquery` asynchronously (with lowercase multi-region location `us` instead of `US`). `wait_for_bigquery_entry()` retries `NotFound` with exponential backoff before attaching custom aspects or links.
4. **Cross-Project FQN & `INFORMATION_SCHEMA` Guard (`05.3/demo.sql`):** All SQL tools validate 3-part FQNs through `check_fqn_allowed()` so agents cannot exfiltrate unauthorized external projects or scan `INFORMATION_SCHEMA`.

## Bulk `metadataJobs`, `metadataFeeds`, `changeRequests` & Hosted Remote MCP (`05.4`)

When an OKF estate scales past dozens of concepts, per-file writes hit the **`1,500` write req/min** (versus **`6,000` read req/min**) per-project per-region Dataplex quota. Production pipelines switch to bulk and event-driven primitives:

- **Bulk GCS JSONL `metadataJobs`:**
  - **`IMPORT`:** `< 1 GiB` per JSONL file, **`3 GB` total per job**. `SyncMode.FULL` **deletes** in-scope entries missing from the import file! Control **`F-08`** inside `build_metadata_import_job_spec()` blocks empty file lists and zero-byte JSONL files (preventing catastrophic accidental `FULL` wipes) and requires both `confirm_full_wipe=True` and `entry_group_id in allowed_entry_groups`.
  - **`EXPORT`:** Up to **`1,000,000` entries per file**, **`10 GB`/org/day exported**, and **`100 GB`/org/day scanned** (output GCS bucket must share the VPC-SC perimeter).
- **Pub/Sub `metadataFeeds` (`okf-metadata-feeds`):** Up to **`10 min`** activation delay due to backend caching; delivers at-least-once, unordered, **signature-only** payloads (call `lookup_entry` to hydrate). Publisher IAM is granted strictly to the Dataplex service agent (`service-{PROJECT_NUMBER}@gcp-sa-dataplex.iam.gserviceaccount.com`).
- **`DATA_DOCUMENTATION` `DataScan`:** Generates draft table/column descriptions that stewards inspect and commit into Git OKF bundles (never bypassing `verified[]` review).
- **Batched `requestBatchMetadataChange` (Preview):** Groups up to **`250` operations** into one `ChangeRequest`, with **no transactional rollback** — operations apply individually in dependency order (`delete_links -> delete_entries -> upsert_entries -> upsert_links`).

### Server-Free Hosted Remote MCP (`15` Unique Tools) & Local MCP Toolbox

Workshop #14 runs **zero local FastMCP server**. Agents connect directly to Google Cloud's `3` managed Remote MCP endpoints (`MCP-Protocol-Version: 2026-07-28`, dynamic `header_provider` injecting `x-goog-user-project` and short-lived OAuth tokens) filtered through positive `ANALYST_READONLY_MCP_ALLOWLIST`:

1. **`https://dataplex.googleapis.com/mcp` (`3` tools):** `search_entries`, `lookup_context`, `lookup_entry`.
2. **`https://dataplex.googleapis.com/mcp/data-products` (`11` tools — `10` CRUD + `1` LRO):** `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, `get_operation` (analysts allowlist only the `5` read-only `get_*`/`list_*` tools).
3. **`https://datalineage.googleapis.com/mcp` (`1` tool):** `search_lineage`.
4. **Local MCP Toolbox `v0.31.0+` (`toolbox --prebuilt dataplex --stdio`):** Adds **`search_aspect_types`** *(explicitly not `list_aspect_types`)*, which is absent from the hosted `dataplex.googleapis.com/mcp` endpoint.
5. **Docs-only `kcmd mcp` (`5` tools):** `pull`, `push`, `list-entries`, `lookup-entry`, `modify-entry` — documented and previewed via `command_builder()` only.

## Self-Check Review Questions

1. **A healthcare analytics team requires HIPAA Assured Workloads and CMEK encryption. Should they deploy OKF using Path A (`okf-concept-v03`) or Path B (Preview Knowledge Studio Context Sets)?**
   <details><summary>Answer</summary>Path A (GA `EntryGroup` + custom `okf-concept-v03` `AspectType`). Preview Knowledge Studio and enrichment tasks explicitly exclude VPC-SC, CMEK, DRZ, Access Transparency (AXT), and Assured Workloads (including HIPAA).</details>
2. **Why does `build_metadata_import_job_spec()` reject a zero-byte JSONL file when `sync_mode="FULL"`?**
   <details><summary>Answer</summary>In `FULL` sync mode, Dataplex deletes every in-scope entry absent from the import manifest. An empty GCS export or broken CI job producing a 0-byte JSONL file would wipe the entire `EntryGroup` if submitted unchecked.</details>
3. **Why can a read-only agent granted `roles/dataplex.contentUser` still fail when reading `schema-join` or glossary `EntryLink`s?**
   <details><summary>Answer</summary>`roles/dataplex.contentUser` does not include `dataplex.entryLinks.get`. You must pair it with `roles/dataplex.catalogViewer`.</details>

## Official References

- [Knowledge Catalog Introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction)
- [Knowledge Catalog Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [Knowledge Catalog Quotas & Limits](https://docs.cloud.google.com/knowledge-catalog/docs/quotas)
- [Knowledge Catalog Resource Naming Guidelines (AIP-122)](https://docs.cloud.google.com/knowledge-catalog/docs/guidelines-resources)
- [Remote MCP Overview (`dataplex.googleapis.com/mcp`)](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp)
- [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox)
- [Upstream Knowledge Catalog Connector Guide](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/connectors/gcp-knowledge-catalog.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
