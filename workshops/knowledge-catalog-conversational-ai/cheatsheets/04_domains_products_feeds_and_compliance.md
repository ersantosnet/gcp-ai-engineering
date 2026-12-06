# Cheatsheet 04 — Data Domains, Data Products, `metadataFeeds` & Compliance

## Data Domains vs. Legacy Dataplex Lake Zones

| Dimension | Data Domains (Preview) | Legacy Lake Zones (`Raw` / `Curated`) |
| :--- | :--- | :--- |
| **Organizing Axis** | Business ownership & organizational domains | Physical storage & ingestion stage |
| **Hierarchy Limits** | Up to `5` nesting levels, `50` direct subdomains | Flat zones inside a single Lake |
| **Scale Caps** | `1,000` domains/region, `500` resources/domain | Asset attachments scoped to GCS/BigQuery |
| **Python SDK `2.22.0`** | **REST v1 fallback** (`build_data_domain_rest_request`) | Legacy Dataplex Lakes API |

## Data Products & Governance Workflows

| Feature | Verified Contract / Limit |
| :--- | :--- |
| `DataProductServiceClient` | GA/Preview; up to **`50` assets/product**, **`3` access groups/product** |
| Contract Aspects | `refresh-cadence`, Gemini `overview`, owner stewardship |
| Governance Workflows (`changeRequests`) | `dataplex_v1.ChangeRequest` present; `ApprovalWorkflowServiceClient` absent in `2.22.0` -> use REST v1 fallback (`build_change_request_rest_request`); **`90-day` TTL** |

## `metadataFeeds` (Event-Driven Governance)

- Publishes catalog mutation events to Pub/Sub (for example `kc-ai-metadata-feeds`).
- **Activation lag:** up to **`10 minutes`** after creation.
- **Delivery & payload:** At-least-once **signature-only** message (entry resource name + change signal, not full aspect contents).
- **Consumer pattern:** Deduplicate on message/event ID -> hydrate entry via `CatalogServiceClient.lookup_entry` -> invalidate LLM context cache or trigger drift alert.

## Fine-Grained Access & Preview Compliance Boundaries

| Control / Feature | Compliance Status |
| :--- | :--- |
| BigQuery `DataPolicy` dynamic masking & row-access policies | GA; policy tags **exempt** from Data Catalog `2026-06-01` deprecation |
| Universal Catalog core (`Entry`, `AspectType`, Search) | GA; supports IAM trimming, VPC-SC, CMEK |
| **Knowledge Studio, Context Sets, Enrichment Tasks, Governance Workflows** | **Preview — no CMEK / VPC-SC / DRZ / Assured Workloads guarantees yet** |
| **Data Lineage (`datalineage.googleapis.com`)** | **30-day retention; no CMEK** |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
