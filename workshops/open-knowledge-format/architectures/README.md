# Architecture Decision Records (`architectures/`)

System blueprint and seven module-aligned Architecture Decision Records (ADRs) documenting verified OKF v0.3 specification contracts, server-free runtime boundaries, security controls (`F-01`–`F-08`), Knowledge Catalog integration paths, and ADK `2.15.0` safety invariants.

| ID | Document | Decision Focus |
| :---: | :--- | :--- |
| `00` | [Gold-Standard Workshop Blueprint](00_gold_standard_workshop_blueprint.md) | End-to-end 3-layer portable + enterprise topology, server-free boundary, and Org-Policy Terraform posture |
| `01` | [ADR-01: YAML 1.2 SafeLoader & Bundle Containment](01_adr_yaml12_and_bundle_boundaries.md) | Stripping PyYAML 1.1 boolean resolvers, dual `1 MiB` / `64 KB` caps, `os.path.commonpath` confinement, and `W120` non-concepts |
| `02` | [ADR-02: Trust Tiers, Freshness & Lossless v0.2 Migration](02_adr_trust_freshness_and_v02_migration.md) | Current-only verifications (`I204`), `team:` as `machine-confirmed`, trivial-edit rule, cycle-safe `superseded_by`, and `v0.2`↔`v0.3` bridge |
| `03` | [ADR-03: Validation Tiers, Progressive Disclosure & Offline SVG Viewer](03_adr_validation_progressive_disclosure_and_svg_viz.md) | Validator / `okflint` / `okf-cli` gates, 7-flag scanner + greedy `context_budget`, and zero-CDN CSP-hardened `viz.html` |
| `04` | [ADR-04: Deterministic SQL Attestation & Authoritative Job Re-Read](04_adr_deterministic_sql_attestation.md) | `O(n)` finite-state GoogleSQL tokenizer (`<= 64 KB`), BigQuery `@param` execution, `50 MiB` floor, and `sql_equality` fidelity |
| `05` | [ADR-05: Dual-Path Knowledge Catalog Bridge & Hosted Remote MCP](05_adr_dual_path_knowledge_catalog_bridge.md) | GA Path A (`okf-retail-v03` / `okf-concept-v03`) vs. Preview Path B (`okf-retail-context-set`), compliance gates, quotas, and `15`-tool Remote MCP |
| `06` | [ADR-06: Fresh Apache-2.0 Skills, Ossie Pairing & IP-Pinned Web Ingestion](06_adr_skills_ossie_and_ssrf_web_ingestion.md) | Collision-free skills, `.well-known/okf` non-standardized note, Apache Ossie `0.1.1` `hmac.compare_digest`, and SSRF-hardened `web_fetcher.py` |
| `07` | [ADR-07: Four Separated ADK 2.15 Packages & Fail-Closed 3-Layer Safety](07_adr_four_package_adk_and_fail_closed_safety.md) | Least-privilege ADK split, direct `LlmAgent` `Workflow` edges, `Layer 1 -> DLP v2 -> Model Armor REP`, and 100-pt anti-cheater grading |

## Navigation

- [Workshop Home](../README.md)
- [Textbook Lectures](../lectures/README.md)
- [Operator Cheatsheets](../cheatsheets/README.md)
- [Marp Slide Decks](../slides/README.md)
- [Official Reference Catalog](../references/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
