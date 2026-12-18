# Quick-Reference Cheatsheets (`cheatsheets/`)

Six operator-ready lookup matrices covering OKF v0.3 YAML 1.2 parsing, trust & conflict resolution, deterministic SQL attestation, Knowledge Catalog Path A vs. Path B IAM/mapping, quotas & `15`-tool Remote MCP, and ecosystem security/FinOps.

| Sheet | Title | Best For |
| :---: | :--- | :--- |
| `01` | [YAML 1.2, Frontmatter & Bundle Conformance](01_yaml12_and_frontmatter_rules.md) | Checking dual `1 MiB`/`64 KB` caps, YAML 1.2 booleans, RFC 3339 rules, file classification, and `W120` |
| `02` | [Trust Tiers, Freshness, Conflict Precedence & v0.2 Migration](02_trust_freshness_and_conflict_resolution.md) | Auditing `<scheme>:<id>` actors, `I204`, trivial-edit rule, `superseded_by` cycles, and `v0.2`↔`v0.3` mapping |
| `03` | [`Attested Computation`, BigQuery Parameters & `sql_equality`](03_attested_computation_and_sql_equality.md) | Wiring `@param` contracts, `50 MiB` caps, `O(n)` SQL tokenizing, and 4-component COGS verification |
| `04` | [Knowledge Catalog Path A vs. Path B, AIP-122 & IAM](04_knowledge_catalog_path_a_vs_path_b_and_iam.md) | Choosing GA `okf-concept-v03` vs. Preview Context Sets, checking Preview exclusions, and setting IAM roles |
| `05` | [Knowledge Catalog Quotas, `15`-Tool Remote MCP & CLI Preview](05_quotas_remote_mcp_and_cli_preview.md) | Looking up `1,500` W / `6,000` R quotas, `metadataJobs`, `15` hosted MCP tools, MCP Toolbox, and `@google-cloud/kcmd` |
| `06` | [Ecosystem Linters, SSRF/Safety Gates, ADK 2.15 & FinOps](06_ecosystem_security_and_finops.md) | Running `okflint`/`okf-cli`, IP-pinned fetchers, 3-layer fail-closed safety, Ossie `hmac.compare_digest`, and token pricing |

## Navigation

- [Workshop Home](../README.md)
- [Textbook Lectures](../lectures/README.md)
- [Architecture Decision Records](../architectures/README.md)
- [Marp Slide Decks](../slides/README.md)
- [Official Reference Catalog](../references/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
