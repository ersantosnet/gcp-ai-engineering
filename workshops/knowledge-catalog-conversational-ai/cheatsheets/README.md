# Quick-Reference Cheatsheets (`cheatsheets/`)

Operator-ready lookup tables covering search predicates, verified SDK contracts, IAM & OAuth matrices, quotas, safety gates, cross-cloud connectors, and FinOps formulas.

| Sheet | Title | Best For |
| :---: | :--- | :--- |
| `01` | [Search Predicates & `lookup_context`](01_search_predicates_and_lookup_context.md) | Filtering `search_entries` and bounding `lookup_context` token budgets |
| `02` | [Glossaries, `schema-join` & OKF `v0.2`](02_glossaries_schema_join_and_okf.md) | `EntryLink` rules, mandatory system aspect, and `@google-cloud/kcmd` CLI |
| `03` | [Auto DQ, Profiling & Streaming Lineage](03_auto_dq_profiling_and_lineage.md) | 7 DQ dimensions, `${data()}`, REST v1 fallbacks, OpenLineage v1 |
| `04` | [Domains, Products, Feeds & Compliance](04_domains_products_feeds_and_compliance.md) | Data Domains vs Lake Zones, `metadataFeeds`, masking & Preview limits |
| `05` | [Cross-Cloud Connectors & Looker Sync](05_cross_cloud_and_looker_sync.md) | `dbt Core`, Unity, Horizon, SAP BDC (`CSN`), Looker Core LookML fields |
| `06` | [CA API (`v1` vs `v1beta`) & Gemini Enterprise](06_ca_api_and_gemini_enterprise.md) | `Chat` vs `QueryData`, `ExampleQuery`, OAuth 2.1 vs 2.0, A2A, `CheckGrounding` |
| `07` | [ADK 2.15, Remote MCP, Safety & FinOps](07_adk_mcp_safety_and_finops.md) | 15 MCP tools, canonical imports, 3-layer gate, `billableTokenUsage`, quotas |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
