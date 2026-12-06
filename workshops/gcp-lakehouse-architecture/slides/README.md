# Google Cloud Lakehouse Architecture — Marp Presentation Decks

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures Hub](../architectures/README.md) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Lectures Hub](../lectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Official References](../references/README.md)

Four presenter-ready **Marp** slide decks (12 slides each) accompanying [`workshops/gcp-lakehouse-architecture/`](../README.md) across all ten curriculum modules, fifteen Break-It labs, the interactive Lakehouse Architecture Studio (`127.0.0.1:8092`), and the capstone platform.

## Slide Deck Index

Select a presenter deck below (each includes `marp: true` YAML frontmatter, 12 slides, Mermaid visuals, and presenter speaker notes):

| # | Deck File | Modules Covered | Slide Count | Core Presentation Arc |
| :---: | :--- | :---: | :---: | :--- |
| **01** | [`01_foundations_storage_security_and_finops_deck.md`](./01_foundations_storage_security_and_finops_deck.md) | Modules `00`–`02` (`01.1`–`02.4`) | `12` | Dual-location spine (`us-central1` + `US` public datasets), 5 Lakehouse archetypes, GCS HNS / Rapid Cache, Iceberg v3 `.puffin` deletion vectors, org hierarchy, IAM Agent Identity + CAA/IAP, VPC-SC Dry-Run, KMS Autokey / EKM, SecOps Log Analytics, `FOCUS` FinOps, and Managed DR |
| **02** | [`02_medallion_governance_lineage_and_sdp_deck.md`](./02_medallion_governance_lineage_and_sdp_deck.md) | Modules `03`–`04` (`03.1`–`04.4`) | `12` | Seven-dimension Physical vs. Copy-on-Write vs. Logical vs. Hybrid Medallion, certified `DataProducts` + `changeRequests`, DP Clean Rooms vs. Confidential Space, Knowledge Catalog domains/aspects/insights, `GraphProfile`, Auto-DQ, OpenLineage + 3 Remote MCPs, and SDP multi-cloud discovery |
| **03** | [`03_engines_streaming_orchestration_and_federation_deck.md`](./03_engines_streaming_orchestration_and_federation_deck.md) | Modules `05`–`07` (`05.1`–`07.4`) | `12` | Managed Spark Lightning Engine, Cloud Run micro-ETL, Pub/Sub BQ->Iceberg + SMTs, Managed Kafka Connect, Dataflow Beam YAML 1 GBps tuning, Zero-ETL, MV Replicas, Dataform 3.0, Composer 3 Remote MCP, Eventarc + Workflows, keyless CI/CD, Borderless Lakehouse Cross-Cloud Connections GA, and SAP BDC publish |
| **04** | [`04_migration_semantics_bi_and_ai_ops_deck.md`](./04_migration_semantics_bi_and_ai_ops_deck.md) | Modules `08`–`10` (`08.1`–`10.4`) + [`studio/`](../studio/README.md) | `12` | Zero-downtime Dataflow `ICEBERG_CDC` / `DELTA_LAKE_CDC`, Hive Catalog Endpoint, STS/DTS, egress break-even, unified LookML / MetricFlow / Context Sets semantics, Conversational Analytics, Gemini Enterprise Federated Query, Lakehouse MLOps / AgentOps / AIOps, DLP-before-Armor, Studio (`:8092`), and Capstone |

## Rendering HTML or PDF Slides with Marp CLI

Preview the decks directly in VS Code with the Marp extension or export standalone HTML / PDF handouts outside the repository before classroom delivery:

```bash
# Export Deck 01 (Modules 00-02) to HTML
npx @marp-team/marp-cli@latest workshops/gcp-lakehouse-architecture/slides/01_foundations_storage_security_and_finops_deck.md -o /tmp/lakehouse_deck01.html

# Export Deck 02 (Modules 03-04) to HTML
npx @marp-team/marp-cli@latest workshops/gcp-lakehouse-architecture/slides/02_medallion_governance_lineage_and_sdp_deck.md -o /tmp/lakehouse_deck02.html

# Export Deck 03 (Modules 05-07) to HTML
npx @marp-team/marp-cli@latest workshops/gcp-lakehouse-architecture/slides/03_engines_streaming_orchestration_and_federation_deck.md -o /tmp/lakehouse_deck03.html

# Export Deck 04 (Modules 08-10 + Studio) to PDF
npx @marp-team/marp-cli@latest workshops/gcp-lakehouse-architecture/slides/04_migration_semantics_bi_and_ai_ops_deck.md -o /tmp/lakehouse_deck04.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
