# Architecture Decision Records (`architectures/`)

System blueprint and nine module-aligned Architecture Decision Records (ADRs) documenting verified SDK boundaries, trade-offs, failure modes, and security invariants.

| ID | Document | Decision Focus |
| :---: | :--- | :--- |
| `00` | [Gold-Standard Workshop Blueprint](00_gold_standard_workshop_blueprint.md) | End-to-end 4-layer platform architecture, 4-vertical estate, and hybrid executable profile |
| `01` | [ADR-01: Universal Catalog Core & `lookup_context`](01_adr_catalog_core_and_lookup_context.md) | Project-owned synthetic mesh, async `@bigquery` retry, and YAML token compression |
| `02` | [ADR-02: Semantic Layer, `schema-join` & OKF `v0.2`](02_adr_semantics_schema_join_and_okf.md) | Business Glossaries, single mandatory `schema-join` aspect, and tool-managed `catalog.yaml` |
| `03` | [ADR-03: Trust Signals, REST v1 Fallbacks & Lineage](03_adr_dq_profiling_and_lineage.md) | Unstructured profiling REST fallback, Auto DQ circuit breaker, and streaming PII trace |
| `04` | [ADR-04: Data Domains, Products & `metadataFeeds`](04_adr_domains_products_and_feeds.md) | Separating Data Domains from Lake Zones, signature-only Pub/Sub hydration, Preview limits |
| `05` | [ADR-05: Cross-Cloud Federation & Looker Bridge](05_adr_cross_cloud_and_looker_bridge.md) | Local `dbt` + gated SaaS blueprints (Unity/Horizon/SAP BDC) + Looker Core auto-sync |
| `06` | [ADR-06: `Chat` (`v1`) vs `QueryData` (`v1beta`)](06_adr_conversational_analytics_routing.md) | Engine dispatch guardrail, 3-Tier Context Priority, and FinOps job labeling |
| `07` | [ADR-07: Gemini Enterprise Auth, Gateway & Grounding](07_adr_gemini_enterprise_auth_and_gateway.md) | Assistant toggle, OAuth 2.1 vs 2.0, dual-AlloyDB caveat, Gateway vs direct A2A, `CheckGrounding` |
| `08` | [ADR-08: ADK 2.15, Remote MCP & 3-Layer Safety](08_adr_adk_mcp_and_safety_split.md) | Identifier-safe `adk_agents/`, DLP-in-TF / Model-Armor-in-SDK split, causal ordering |
| `09` | [ADR-09: 4-Tier Ablation, FinOps & Anti-Cheater Grading](09_adr_eval_finops_and_capstone_grader.md) | Paired bootstrap CIs, `billableTokenUsage`, `NonceDlpSpy` rubric, and Studio isolation |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
