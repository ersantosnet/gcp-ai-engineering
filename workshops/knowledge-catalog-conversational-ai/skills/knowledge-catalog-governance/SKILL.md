---
name: knowledge-catalog-governance
description: Enforce metadata-before-SQL discovery, sensitivity gating, certified table selection, and Cloud DLP v2 before Regional Model Armor screening when answering analytical questions over Google Cloud Knowledge Catalog.
---

# Knowledge Catalog Governance Skill

Follow this mandatory sequence before generating or executing any BigQuery SQL:

1. **Discover via Catalog, Never `INFORMATION_SCHEMA`:** Search governed assets with `search_entries` (`semantic_search=True` + scoped `aspect:` predicates) instead of scanning `INFORMATION_SCHEMA`.
2. **Compress Context Within Budget:** Call `lookup_context` on at most `10` candidate entries per call using `options={"format": "yaml", "context_budget": "..."}` rather than dumping raw `lookup_entry` payloads.
3. **Fail Closed at `0 B` Billed:** Block tables tagged `RESTRICTED_PII`, `BRONZE_ADHOC`, `is_certified=false`, or failing Auto Data Quality scorecards before invoking BigQuery.
4. **Apply Canonical Semantics & Joins:** Use linked Business Glossary definitions (for example `Net Realized Margin`, `Regulatory Default`, `Incurred Loss Ratio`, `30-Day Unplanned Readmission Rate`) and verified `schema-join` `EntryLink` keys (`dataplex-types.global.schema-join`).
5. **Respect Cost & Engine Contracts:** Enforce read-only SQL, `maximum_bytes_billed >= 52_428_800` (`50 MiB`), FinOps labels (`ca-bq-job=true`, `data-agent-id`), and route BigQuery/Looker through `DataChatService.Chat` (`v1`), reserving `QueryData` (`v1beta`) strictly for the 6 operational database engines.
6. **Screen Strictly in Order:** De-identify PII via Cloud DLP v2 **before** invoking Regional Model Armor REP (`modelarmor.<region>.rep.googleapis.com`).
