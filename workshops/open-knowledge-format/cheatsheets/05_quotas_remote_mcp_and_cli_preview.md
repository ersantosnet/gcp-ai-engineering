# Cheatsheet 05 — Knowledge Catalog Quotas, `15`-Tool Remote MCP & CLI Preview

## Verified Knowledge Catalog Quotas & Limits

| Resource / API | Hard Limit or Quota | Operational Rule |
| :--- | :--- | :--- |
| Entries & aspects write rate | **`1,500` req/min** per project per region | Upstream `toolbox/mdcode` warns: *"Scale is untested beyond the 14-file demo. Push is per-file, and Dataplex enforces quotas."* Use bulk `metadataJobs` at scale. |
| Entries & aspects read rate | **`6,000` req/min** per project per region | Applies to `lookupEntry`, `getEntry`, `listEntries`. |
| `Aspect.data` payload | **`120 KB`** UTF-8 JSON (`schema` & `data-profile` exempt; `data-profile` **`1 MB`**) | Split oversized narratives into `overview.content` or child entries. |
| `overview.content` length | **`100 KiB`** | Holds Markdown/HTML concept body. |
| `lookupContext` resources | **`<= 10` entries** per request | Formats: `yaml` (default), `xml`, `json`; soft `context_budget`. |
| `searchEntries` result cap | **`500`** keyword-only (`semanticSearch=false`) / **`100`** semantic | Combine structured predicates (`aspect:`, `parent:`) with semantic ranking. |
| `metadataJobs` (`IMPORT`) | **`< 1 GiB`** per JSONL file · **`3 GB`** total per job | Block empty/zero-byte `FULL` imports (`F-08`); require `confirm_full_wipe=True` + allowlist. |
| `metadataJobs` (`EXPORT`) | **`1,000,000`** entries/file · **`10 GB`**/org/day exported · **`100 GB`**/org/day scanned | Output GCS bucket must reside inside the same VPC-SC perimeter. |
| `metadataFeeds` (Pub/Sub) | Up to **`10 min`** activation delay | At-least-once, unordered, signature-only events; hydrate via `lookup_entry`. |
| `requestBatchMetadataChange` | **`<= 250` operations** · **no transactional rollback** | Executes individually: delete links -> delete entries -> upsert entries -> upsert links. |
| Business Glossaries | **`5,000`** terms · **`200`** categories · **`3`** nested levels | Overview max `120 KB`; Description max `1 KB`. |
| `EntryLink` & `schema-join` | Max **`1`** system aspect per link; no self-links | Merge precedence: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`**. |
| Data Products | **`1,000`** / project / region · **`10`** added/call · **`50`** max assets · **`3`** access groups | Assets must match the data product's region. |
| Knowledge Studio enrichment | **`<= 500`** targets/task · **`100`** `AgentTask`s / project / region | Default auto-publish gates: confidence **`>= 0.85`**, eval accuracy drop **`<= 5 pp`**, zero invalid proposals. |

## Three Hosted Remote MCP Endpoints (`15` Unique Tools) & Local MCP Toolbox

Workshop #14 runs **server-free** (zero local FastMCP server). All hosted Remote MCP calls pass `MCP-Protocol-Version: 2026-07-28` and use a dynamic `header_provider` attaching `x-goog-user-project` and a short-lived OAuth token.

| Endpoint / Transport | Tool Count | Full Tool Names | Analyst Read-Only `tool_filter` Allowlist |
| :--- | :---: | :--- | :--- |
| `https://dataplex.googleapis.com/mcp` (`StreamableHTTP`) | `3` | `search_entries`, `lookup_context`, `lookup_entry` | `search_entries`, `lookup_context`, `lookup_entry` |
| `https://dataplex.googleapis.com/mcp/data-products` (`StreamableHTTP`) | `10` + `1` LRO | `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, `get_operation` | `get_data_product`, `list_data_products`, `get_data_asset`, `list_data_assets`, `get_operation` |
| `https://datalineage.googleapis.com/mcp` (`StreamableHTTP`) | `1` | `search_lineage` | `search_lineage` |
| Local **MCP Toolbox `v0.31.0+`** (`toolbox --prebuilt dataplex --stdio`) | Local | Exposes **`search_aspect_types`** *(not `list_aspect_types`; absent from hosted `dataplex.googleapis.com/mcp`)* | Read-only via `DATAPLEX_PROJECT` |
| Docs-only **`kcmd mcp`** (`@google-cloud/kcmd`) | `5` | `pull`, `push`, `list-entries`, `lookup-entry`, `modify-entry` | Docs-only `command_builder()` preview (`executed: False`) |

## Docs-Only `@google-cloud/kcmd` CLI Preview (`F-07`)

> [!WARNING]
> **Package Name Collision:** Always target the scoped **`@google-cloud/kcmd`** package. Do **not** install unscoped `kcmd`, which collides with unrelated projects such as the TypeScript Apache Kafka CLI (`cengler/kcmd`). Never auto-execute unpinned `npx` or piped shell installer commands from notebooks or agent tools.

```python
from okf_lab.catalog_bridge import command_builder

preview = command_builder("push", bundle_path="data/bundles/acme_retail_v02_context_set", dry_run=True)
assert preview["executed"] is False
print(preview["argv"])
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
