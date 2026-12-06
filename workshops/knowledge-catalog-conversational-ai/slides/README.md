# Marp Slide Decks (`slides/`)

Presentation-ready [Marp](https://marp.app/) Markdown decks paired with the two-day bootcamp and half-day executive overview tracks.

| Deck | Modules | Topics |
| :--- | :---: | :--- |
| [01 — Knowledge Catalog Context Fabric](01_knowledge_catalog_context_fabric.md) | `M01`–`M04` | Why raw NL2SQL fails, Universal Catalog metamodel, `lookup_context`, Glossaries, `schema-join`, OKF `v0.2`, Auto DQ, Streaming Lineage, Data Domains vs Lake Zones, `metadataFeeds`, masking & RLS |
| [02 — Cross-Cloud, CA API & Gemini Enterprise](02_cross_cloud_ca_and_gemini_enterprise.md) | `M05`–`M07` | `dbt Core`, Unity & Horizon, SAP BDC zero-copy, Looker Core auto-sync, 3-Tier Context Priority, `Chat` (`v1`) vs `QueryData` (`v1beta`), Gemini Enterprise toggle, OAuth 2.1 vs 2.0, A2A, Registry/Gateway, `CheckGrounding` |
| [03 — ADK 2.15 Agents, Safety & Capstone](03_adk_agents_safety_and_capstone.md) | `M08`–`M09` | 3 Hosted Remote MCP endpoints, MCP Toolbox, `adk_agents/`, compiled `Workflow` DAG, 3-layer safety gate (Metadata -> DLP v2 -> Model Armor REP), 4-tier ablation, FinOps, 100-pt Capstone & Studio |

## Rendering Slides Locally

```bash
npx @marp-team/marp-cli@latest slides/01_knowledge_catalog_context_fabric.md --html -o /tmp/deck01.html
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
