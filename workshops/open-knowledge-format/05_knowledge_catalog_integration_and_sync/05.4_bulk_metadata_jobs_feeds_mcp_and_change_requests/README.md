# 05.4 — Bulk `metadataJobs`, Feeds, Hosted MCP & `changeRequests`

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [09 · Distributed aggregation and parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · **Module Hub:** [Module 05 — Knowledge Catalog Integration & Sync](../README.md) · **Lecture:** [Lecture 05](../../lectures/05_knowledge_catalog_integration_and_sync.md) · **Cheatsheet:** [Quotas, Remote MCP & CLI Preview](../../cheatsheets/05_quotas_remote_mcp_and_cli_preview.md)

Per-file `create_entry` / `update_entry` loops work cleanly for a `14`-file pilot, yet enterprise knowledge estates hold thousands of tables, metrics, and policies across dozens of repositories. At fleet scale, three architectural pillars replace interactive single-entry RPC loops:

1. **Bulk GCS JSONL `metadataJobs` (`IMPORT` / `EXPORT`):** Parallel cloud-side ingestion and snapshotting guarded against empty-file `FULL` sync wipes (`F-08`).
2. **Event-Driven & Batched Governance (`metadataFeeds`, `DATA_DOCUMENTATION` `DataScan`, `changeRequests`):** Pub/Sub change notifications, AI-drafted documentation scans, and bounded `<= 250`-operation batch change workflows.
3. **Server-Free Managed MCP Consumption:** Direct agent connectivity to Google Cloud's **`3` hosted Remote MCP endpoints (`15` unique tools)** paired with local **MCP Toolbox `v0.31.0+`** (`search_aspect_types`) and docs-only `kcmd mcp` previews — with zero local FastMCP server to patch or host.

## 🧠 Intuition First

Distributed data systems switch from row-by-row RPCs to **chunked, bounded parallel batches** whenever per-item overhead dominates throughput. Writing `15,000` OKF entries one RPC at a time hits Knowledge Catalog's `1,500` write req/min ceiling for at least `10` minutes and invites partial failure. Sharding those `15,000` entries into Cloud Storage JSONL files under `1 GiB` per file and `3 GB` per job offloads ingestion into parallel Dataplex workers.

Consider the minimum number of GCS JSONL import jobs $J$ required to ingest $B_{\text{total}}$ bytes of serialized OKF metadata under the `3 GB` (`3,000,000,000` B) per-job ceiling and `< 1 GiB` (`1,073,741,824` B) per-file ceiling:

$$J = \left\lceil \frac{B_{\text{total}}}{3{,}000{,}000{,}000} \right\rceil, \qquad F_{\text{files}} \ge \left\lceil \frac{B_{\text{total}}}{1{,}073{,}741{,}823} \right\rceil$$

```python
import math
from okf_lab.catalog_bridge import MAX_IMPORT_FILE_BYTES, MAX_IMPORT_JOB_BYTES

total_bytes = 2_400_000_000  # 2.4 GB fleet export
jobs_needed = math.ceil(total_bytes / MAX_IMPORT_JOB_BYTES)            # 1 job
min_shards = math.ceil(total_bytes / (MAX_IMPORT_FILE_BYTES - 1))      # 3 shards (< 1 GiB each)
```

Yet parallelism magnifies blast radius if input validation is sloppy: submitting a **zero-byte JSONL file** in `SyncMode.FULL` tells Dataplex *"the target `EntryGroup` now has zero entries — delete everything."* Control **`F-08`** inside `build_metadata_import_job_spec()` makes that outage structurally impossible.

## Bulk Operations, Event Feeds & Server-Free MCP Architecture

```mermaid
flowchart TB
    GIT["OKF Fleet Export (GCS JSONL Shards < 1 GiB, <= 3 GB/job)"] --> F08["F-08 Guard: Non-Empty Files + Allowlist + confirm_full_wipe"]
    F08 --> IMP["metadataJobs IMPORT / EXPORT (1M entries/file, 10 GB/day)"]
    IMP --> KC["Knowledge Catalog (EntryGroup okf-retail-v03)"]
    SCAN["DATA_DOCUMENTATION DataScan (Draft Seeding)"] --> KC
    CR["requestBatchMetadataChange (<= 250 ops, No Rollback)"] --> KC
    KC --> FEED["Pub/Sub metadataFeeds (10 min Delay, Signature-Only)"]
    FEED --> HYD["Consumer Hydrates via lookup_entry"]
    KC --> MCP1["Hosted Remote MCP: 3 Endpoints / 15 Unique Tools (2026-07-28)"]
    KC --> MCP2["Local MCP Toolbox v0.31.0+: search_aspect_types"]
```

### Bulk Jobs, Feeds & Batch Change Contracts

| Primitive | Verified Quotas & Limits | Critical Operational Safeguard |
| :--- | :--- | :--- |
| **`metadataJobs` (`IMPORT`)** | **`< 1 GiB`** per JSONL file (`1,073,741,824` B) · **`<= 3 GB`** (`3,000,000,000` B) total per job | **Control `F-08`:** Reject empty file lists & `0`-byte files; `SyncMode.FULL` requires `confirm_full_wipe=True` AND `entry_group_id in allowed_entry_groups` |
| **`metadataJobs` (`EXPORT`)** | **`1,000,000`** entries/file · **`10 GB`**/org/day exported · **`100 GB`**/org/day scanned | Destination GCS bucket must reside inside the same VPC-SC perimeter |
| **Pub/Sub `metadataFeeds`** | Up to **`10 min`** activation delay (backend cache propagation) | At-least-once, unordered, **signature-only** messages; hydrate via `lookup_entry`; grant `roles/pubsub.publisher` strictly to `service-{PROJECT_NUMBER}@gcp-sa-dataplex.iam.gserviceaccount.com` |
| **`DATA_DOCUMENTATION` `DataScan`** | Automated draft table & column descriptions | Commit drafts into Git OKF bundles for steward review; never auto-mark `verified[]` |
| **`changeRequests` (Preview)** | **`1`..`250` operations** per `requestBatchMetadataChange` | **No transactional rollback** — operations apply individually in dependency order: `delete_links -> delete_entries -> upsert_entries -> upsert_links` |

### Server-Free Hosted Remote MCP (`15` Unique Tools) & Local MCP Toolbox

Workshop #14 ships **zero local FastMCP server**. Agents authenticate via a dynamic `header_provider` attaching `x-goog-user-project`, a short-lived OAuth bearer token, and **`MCP-Protocol-Version: 2026-07-28`**:

| Endpoint / Transport | Tool Count | Full Tool Inventory | Analyst Read-Only `tool_filter` Allowlist |
| :--- | :---: | :--- | :--- |
| `https://dataplex.googleapis.com/mcp` (`StreamableHTTP`) | `3` | `search_entries`, `lookup_context`, `lookup_entry` | All `3` tools |
| `https://dataplex.googleapis.com/mcp/data-products` (`StreamableHTTP`) | `10` + `1` LRO | `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, `get_operation` | `get_data_product`, `list_data_products`, `get_data_asset`, `list_data_assets`, `get_operation` |
| `https://datalineage.googleapis.com/mcp` (`StreamableHTTP`) | `1` | `search_lineage` | `search_lineage` |
| Local **MCP Toolbox `v0.31.0+`** (`toolbox --prebuilt dataplex --stdio`) | Local | Exposes **`search_aspect_types`** *(explicitly NOT `list_aspect_types`; absent from hosted `dataplex.googleapis.com/mcp`)* | Read-only via `DATAPLEX_PROJECT` |
| Docs-only **`kcmd mcp`** (`@google-cloud/kcmd`) | `5` | `pull`, `push`, `list-entries`, `lookup-entry`, `modify-entry` | Previewed strictly via `command_builder("mcp")` (`executed: False`) |

> [!CAUTION]
> **Partial-Failure Semantics on `requestBatchMetadataChange`:** Batched change requests (`<= 250` operations) do **not** provide all-or-nothing transactional rollback. If operation `#180` fails validation, operations `#1` through `#179` remain committed. Always design batch operations idempotently and inspect per-operation status entries in the response.

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in default `--dry-run` mode to exercise every bulk guard, batch change builder, and MCP inventory check offline:

1. **Guarded `metadataJobs` `IMPORT` (`F-08`):** Build a valid `INCREMENTAL` GCS JSONL import spec and confirm that (a) a zero-byte file in `FULL` mode, (b) `FULL` mode without `confirm_full_wipe=True`, (c) an unlisted `entry_group_id`, (d) a `>= 1 GiB` single file, and (e) a `> 3 GB` combined job all raise `ValueError`.
2. **Batched `changeRequests` (`<= 250` ops):** Build a valid multi-operation batch via `build_batch_change_request()` verifying `transactional_rollback == False` and exact 4-phase dependency order, then confirm `251` operations raises `ValueError`.
3. **Pub/Sub `metadataFeeds` & `DATA_DOCUMENTATION` Contract:** Inspect the signature-only Pub/Sub hydration workflow (`10 min` activation delay) and draft-only `DATA_DOCUMENTATION` review gate.
4. **Server-Free Remote MCP & MCP Toolbox Verification:** Assert `HOSTED_MCP_ENDPOINTS` contains exactly `3` endpoints and `15` unique tools under `MCP_PROTOCOL_VERSION = "2026-07-28"`, confirm `ANALYST_READONLY_MCP_ALLOWLIST` excludes every mutating `create_*`/`update_*`/`delete_*` tool, verify `MCP_TOOLBOX_PREBUILT_TOOL == "search_aspect_types"`, and preview `kcmd mcp` (`5` tools, `executed=False`).

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests",
  "dry_run": true,
  "metadata_import_f08": {
    "valid_incremental_spec": {
      "type": "IMPORT",
      "verified_total_bytes": 2048000
    }
  },
  "batch_change_requests": {
    "max_operations": 250,
    "transactional_rollback": false,
    "execution_order": ["delete_links", "delete_entries", "upsert_entries", "upsert_links"]
  },
  "server_free_mcp_surface": {
    "protocol_version": "2026-07-28",
    "hosted_endpoint_count": 3,
    "unique_hosted_tool_count": 15,
    "analyst_readonly_tool_count": 9,
    "local_mcp_toolbox_prebuilt_tool": "search_aspect_types"
  }
}
```

### Production Rollout Checklist

Before enabling bulk ingestion or live Remote MCP connections in production:

1. **Enforce Control `F-08` in CI:** Require verified non-zero GCS JSONL file sizes (`< 1 GiB` per file, `<= 3 GB` per job) and keep `sync_mode="INCREMENTAL"` unless an operator explicitly approves `confirm_full_wipe=True` on an allowlisted `EntryGroup`.
2. **Respect `metadataFeeds` timing:** Wait up to `10` minutes after creating or updating a feed before asserting Pub/Sub notifications arrive, and hydrate every signature-only event with `lookup_entry`.
3. **Lock Remote MCP with positive allowlists:** Pass `MCP-Protocol-Version: 2026-07-28` and apply `ANALYST_READONLY_MCP_ALLOWLIST` so read-only agents never receive `create_*`, `update_*`, or `delete_*` Data Product tools.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 05.4 bulk jobs, batch change requests, and 15-tool Remote MCP audit offline
uv run python 05_knowledge_catalog_integration_and_sync/05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/demo.py --dry-run

# 2. Verify exercise starter raises NotImplementedError
uv run python 05_knowledge_catalog_integration_and_sync/05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/exercise.py

# 3. Run the verified reference solution
uv run python 05_knowledge_catalog_integration_and_sync/05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `plan_safe_jsonl_import(gcs_sizes, *, sync_mode, entry_group_id, allowed_entry_groups, confirm_full_wipe)` — delegate to `build_metadata_import_job_spec()` and verify all `F-08` caps (`< 1 GiB`/file, `<= 3 GB`/job, non-zero byte sizes, allowlist + explicit wipe confirmation for `FULL`).
2. `chunk_batch_change_requests(operations)` — split an arbitrary list of metadata change operations into sequential `<= 250`-op batches via `build_batch_change_request()` so callers never breach `MAX_BATCH_CHANGE_OPS`.
3. `audit_readonly_mcp_surface()` — verify `HOSTED_MCP_ENDPOINTS` totals `15` unique tools across `3` endpoints, verify `ANALYST_READONLY_MCP_ALLOWLIST` contains zero `create_`/`update_`/`delete_` tools, and assert `MCP_TOOLBOX_PREBUILT_TOOL == "search_aspect_types"`.

Compare your solution against [`solution.py`](./solution.py).

## 💥 Break-It & Failure Traps

| Failure Scenario | Broken Input / Configuration | Production Consequence | Guardrail |
| :--- | :--- | :--- | :--- |
| **Empty-File `FULL` Sync Wipe (`F-08`)** | CI pipeline uploads a `0`-byte JSONL file and triggers `SyncMode.FULL` | Wipes every entry inside the target `EntryGroup` | `build_metadata_import_job_spec()` blocks `size <= 0`, missing `confirm_full_wipe=True`, and unallowlisted groups |
| **Oversize JSONL File or Job** | Single `1.2 GiB` JSONL shard or `3.5 GB` batch | Job rejected at launch (`>= 1 GiB`/file or `> 3 GB`/job) | Pre-flight shard size check against `MAX_IMPORT_FILE_BYTES` and `MAX_IMPORT_JOB_BYTES` |
| **Assumed `changeRequests` Rollback** | Submitting `260` ops or expecting atomic rollback on partial failure | `> 250` rejected; partial failure leaves earlier ops committed | Chunk into `<= 250`-op idempotent batches via `build_batch_change_request()` |
| **Unfiltered Data Products MCP** | Mounting `dataplex.googleapis.com/mcp/data-products` without `tool_filter` | Read-only analyst agent gains `delete_data_product` and `delete_data_asset` | Apply positive `ANALYST_READONLY_MCP_ALLOWLIST` strictly |
| **Hallucinated `list_aspect_types` Tool** | Prompting an agent to call `list_aspect_types` on hosted `dataplex.googleapis.com/mcp` | Tool not found error (`search_aspect_types` lives in local MCP Toolbox `v0.31.0+`) | Route aspect-type discovery to `toolbox --prebuilt dataplex --stdio` (`search_aspect_types`) |

## Key Takeaways

- Guard bulk GCS JSONL `metadataJobs` with Control **`F-08`** (`< 1 GiB`/file, `<= 3 GB`/job, zero-byte block, allowlist, explicit `FULL` wipe confirmation) and plan exports within `1M` entries/file and `10 GB`/`100 GB` daily org limits.
- Account for Pub/Sub `metadataFeeds`' `10 min` activation delay and signature-only payloads, treat `DATA_DOCUMENTATION` scans as unverified drafts, and chunk non-transactional `changeRequests` to `<= 250` ops.
- Run **server-free** over Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools, `MCP-Protocol-Version: 2026-07-28`) with positive read-only allowlists plus local MCP Toolbox `v0.31.0+` (`search_aspect_types`).

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Bulk Metadata Jobs (`IMPORT` / `EXPORT`) | [Import Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/import-metadata) · [Export Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/export-metadata) · [REST `metadataJobs.create`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.metadataJobs/create) |
| Metadata Feeds, Insights & Batch Changes | [Metadata Change Feeds](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) · [Structured Data Insights](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data) · [Request Batch Metadata Changes](https://docs.cloud.google.com/knowledge-catalog/docs/request-batch-metadata-changes) |
| Hosted Remote MCP & Local MCP Toolbox | [MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) · [Use Remote MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) · [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox) · [Lineage MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
