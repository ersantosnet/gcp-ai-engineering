# Google Cloud Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents

Cloud-native, live-first flagship workshop showing how **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)** operates as the active semantic, quality, lineage, cross-cloud metadata, and governance layer for **BigQuery Conversational Analytics (`geminidataanalytics`)**, **Looker Core**, **Gemini Enterprise**, and **Google ADK `2.15.0` Agents**.

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Scope & Design:** **9 Modules · 34 Lessons · 35 Five-Badge Notebooks** (Colab, Colab Enterprise, Vertex AI Workbench, BigQuery Studio, and GitHub), **5 identifier-safe ADK `2.15.0` agent packages** under `adk_agents/`, **2 portable Agent Skills**, Org-Policy Terraform + Python lifecycle CLIs, a **100-point anti-cheater capstone grader**, and a **5-tab Showcase Studio** on `http://localhost:8092`.

## Why Knowledge Catalog First?

Most conversational analytics projects fail before the LLM writes its first `SELECT` statement: duplicate staging tables inflate revenue, cryptic codes (`dpd_bkt_cd`, `int_accr_bp`) cause silent unit errors, stale partitions corrupt KPIs, and unrestricted prompts probe PII or `INFORMATION_SCHEMA`. Every metadata artifact in this workshop is tied to four measurable AI outcomes:

1. **Semantic Accuracy (Zero Metric Drift):** Business Glossaries, column `EntryLink`s, mandatory `schema-join` system aspects (`dataplex-types.global.schema-join`), Open Knowledge Format (`OKF v0.2`) Context Sets, and parameterized `ExampleQuery` templates.
2. **Pre-Execution Safety (`0 B` PII & Quality Gating):** Fail-closed Layer 1 metadata gate blocking `RESTRICTED_PII`, `BRONZE_ADHOC`, uncertified, stale-DQ, and `INFORMATION_SCHEMA` queries at **`0 B`** billed, followed strictly by **Cloud DLP v2 (Terraform) before Regional Model Armor REP (Python SDK)**.
3. **Token, Scan & FinOps Discipline:** YAML-compressed `lookup_context` (`<= 10` entries/call, soft `context_budget`), `<= 20` sources recommended per Data Agent (`100` hard cap), `maximum_bytes_billed >= 50 MiB`, `execution_identity` billing unification, `ca-bq-job` & `data-agent-id` labels, and `DATA_DOCUMENTATION` `billableTokenUsage` tracking (`thoughtsTokenCount` billed as output).
4. **Enterprise Discoverability & Federation:** Publish governed context once and consume it across **`dbt Core`**, **Databricks Unity**, **Snowflake Horizon**, **SAP BDC**, **Looker Core**, **BigQuery Conversational Analytics**, **Gemini Enterprise**, **3 Hosted Remote MCP endpoints (15 unique tools)**, **MCP Toolbox**, and **Google ADK `2.15.0` `Workflow` graphs**.

## End-to-End Architecture

```mermaid
flowchart TB
    subgraph Mesh["1. 4-Vertical Synthetic Enterprise Mesh (kc_ai_workshop, 7-Day TTL)"]
        RET["Retail / E-Commerce<br/>(duplicate trap + Cancelled filter)"]
        FIN["FinTech & Lending<br/>(dpd_bkt_cd, int_accr_bp, woff_flg)"]
        INS["Insurance & GCS SOPs<br/>(Incurred Loss Ratio + stale DQ trap)"]
        HC["Healthcare Ops (Synthetic Non-PHI)<br/>(30d readmission + PII lineage trap)"]
    end

    subgraph KC["2. Knowledge Catalog Context Fabric (Modules 01-05)"]
        M1["M01: Entries, AspectTypes, Search & lookup_context"]
        M2["M02: Glossaries, schema-join & OKF v0.2 Context Sets"]
        M3["M03: Profiling, Auto DQ, Insights & Streaming Lineage"]
        M4["M04: Data Domains, Data Products, metadataFeeds & Masking"]
        M5["M05: dbt Core, Unity/Horizon, SAP BDC & Looker Core"]
        MCP["3 Remote MCP Endpoints (15 Unique Tools)"]
    end

    subgraph Consume["3. Conversational Analytics, Gemini Enterprise & ADK 2.15 (Modules 06-09)"]
        M6["M06: geminidataanalytics (Chat v1 vs QueryData v1beta)"]
        M7["M07: Gemini Enterprise Toggle, A2A, Registry & CheckGrounding"]
        M8["M08: ADK 2.15 Workflow + DLP v2 -> Regional Model Armor"]
        M9["M09: 4-Tier Ablation, FinOps & 100-pt Capstone"]
        ST["Showcase Studio (127.0.0.1:8092)"]
    end

    RET & FIN & INS & HC --> M1
    M1 <--> M2 & M3 & M4 & M5
    M2 & M3 & M4 & M5 --> MCP
    MCP --> M6 & M7 & M8
    M6 --> M7 --> M8 --> M9 --> ST
```

## Quickstart

```bash
cd workshops/knowledge-catalog-conversational-ai

# 1. Sync isolated Python 3.12 virtual environment
uv sync

# 2. Configure project ID & inspect pre-flight compass
cp .env.example .env
# Edit .env and set GOOGLE_CLOUD_PROJECT=<your-project-id>

# 3. Preview offline tests & infrastructure dry-runs (zero GCP charges)
uv run pytest -q
uv run python infra/bootstrap_knowledge_catalog.py --dry-run
uv run python infra/teardown_knowledge_catalog.py --dry-run

# 4. Provision base Org-Policy Terraform & seed the 4-vertical dataset
cp infra/terraform.tfvars.example infra/terraform.tfvars
# Edit infra/terraform.tfvars and set project_id = "<your-project-id>"
# For BigQuery Studio / Colab Enterprise on vmExternalIpAccess projects,
# also set enable_network_pga = true before applying and uploading notebooks (~$0.044/hr Cloud NAT; $0 after destroy)
terraform -chdir=infra init
terraform -chdir=infra apply
uv run python infra/bootstrap_knowledge_catalog.py

# 5. Launch Companion Showcase Studio (127.0.0.1:8092)
uv run python -m studio.app

# 6. Launch ADK Web UI over the 5 identifier-safe agent packages
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

> **Start Here:** Open [00_setup_and_knowledge_catalog_compass.ipynb](00_setup_and_knowledge_catalog_compass.ipynb) to validate ADC credentials, 3-plane location routing (`global` / `us-central1` / `US`), and Data Catalog `2026-06-01` deprecation details (BigQuery policy tags exempt). When running uploaded notebooks in **BigQuery Studio** or **Colab Enterprise** on `vmExternalIpAccess`-restricted projects, set **`enable_network_pga = true`** in `infra/terraform.tfvars` and run `terraform -chdir=infra apply` **before uploading notebooks**, then select **`kc-ai-pga-vpc`** / **`kc-ai-pga-subnet`** with **Enable public internet access** unchecked so Cell 2 can clone the public repository from GitHub and install PyPI packages (`28/35` SDK-using notebooks; ~\$0.044/hr subnet-scoped Cloud NAT with zero external VM IPs, \$0 after `terraform destroy`; `enable_network_pga` stays `default = false` in `infra/variables.tf` — see [infra/README.md](infra/README.md)).

## Curriculum Map

### Part I — Knowledge Catalog Context Engineering (Modules 01–05)

| Module | Lessons | Primary Topics & APIs |
| :--- | :---: | :--- |
| [01 — Catalog Foundations & AI Context Model](01_catalog_foundations_and_ai_context_model/README.md) | `01.1`–`01.4` | NL2SQL traps, `Entry`/`AspectType`, async `@bigquery` lag retry, semantic `search_entries`, `lookup_context` YAML compression (`<= 10` entries) |
| [02 — Business Glossaries, Relationships & Context Sets](02_business_glossaries_relationships_and_context_sets/README.md) | `02.1`–`02.4` | `BusinessGlossaryServiceClient`, bulk `metadataJobs` GitOps, `schema-join` single mandatory system aspect, `OKF v0.2` Context Sets, `@google-cloud/kcmd`, Knowledge Studio |
| [03 — Data Quality, Profiling, Insights & Lineage](03_data_quality_profiling_insights_and_lineage/README.md) | `03.1`–`03.4` | Standard / Lightweight / Unstructured (`REST v1`) profiling, 7-dimension Auto DQ circuit breaker, `DATA_DOCUMENTATION` & Enrichment Tasks, `SearchLineageStreaming` & OpenLineage v1 |
| [04 — Data Domains, Products & Event Governance](04_data_domains_products_and_event_governance/README.md) | `04.1`–`04.4` | Data Domains vs legacy Lake Zones (`REST v1`), `DataProductServiceClient`, `changeRequests` (`90-day` TTL), `metadataFeeds` signature-only Pub/Sub, BigQuery `DataPolicy`/RLS & Preview limits |
| [05 — Managed Connectivity & Cross-Cloud Federation](05_managed_connectivity_and_cross_cloud_federation/README.md) | `05.1`–`05.4` | Hands-on `dbt Core` manifest ingestion, Databricks Unity & Snowflake Horizon blueprints, SAP BDC (`CSN` + BigLake Delta Sharing + WIF), Looker Core (`~4h` auto-sync) & Explore Data Agents |

### Part II — Conversational Analytics, Gemini Enterprise & ADK `2.15.0` Agents (Modules 06–09)

| Module | Lessons | Primary Topics & APIs |
| :--- | :---: | :--- |
| [06 — Conversational Analytics & BigQuery Data Agents](06_conversational_analytics_and_bigquery_data_agents/README.md) | `06.1`–`06.3` | 3-Tier Context Priority, `DataAgentServiceClient` (`ExampleQuery`/`QueryParameter`, `Context.SchemaRelationship`), `Chat` (`v1`) vs `QueryData` (`v1beta`, 6 operational DB engines only), `ca-bq-job` labels |
| [07 — Gemini Enterprise, Federated Search & A2A](07_gemini_enterprise_federated_search_and_a2a/README.md) | `07.1`–`07.4` | App-level `Enable Knowledge Catalog` toggle, 1P `OAuth 2.1` vs 3P `OAuth 2.0`, dual-AlloyDB caveat, `allowedDataSources`, A2A `v0.3` / `agents-cli publish gemini`, Agent Registry & Gateway, keyword-only `CheckGroundingClient` |
| [08 — ADK 2.15 Agents, Hosted MCP & Safety Gates](08_adk_agents_hosted_mcp_and_safety_gates/README.md) | `08.1`–`08.4` | 3 Hosted Remote MCP endpoints (15 unique tools), MCP Toolbox (`search_aspect_types`), `discovery_agent` & `enrichment_agent`, compiled `Workflow` DAG, 3-layer Metadata -> DLP v2 -> Regional Model Armor safety gate |
| [09 — Eval, FinOps, Context Testing & Capstone](09_eval_finops_context_testing_and_capstone/README.md) | `09.1`–`09.3` | 4-tier NL2SQL ablation over `eval_golden_20.jsonl` with paired bootstrap CIs, context testing & `billableTokenUsage` FinOps, 100-point anti-cheater capstone `grade.py` |

## Reference Hubs & Supporting Assets

| Hub / Directory | Contents |
| :--- | :--- |
| [lectures/](lectures/README.md) | 9 textbook-depth conceptual lectures (one per module) |
| [architectures/](architectures/README.md) | Gold-standard workshop blueprint (`00`) plus 9 module ADRs (`01`–`09`) |
| [cheatsheets/](cheatsheets/README.md) | 7 operator quick-reference sheets (search syntax, quotas, SDK splits, IAM, safety, FinOps) |
| [slides/](slides/README.md) | 3 Marp slide decks covering Day 1 foundations, cross-cloud/CA/Gemini Enterprise, and ADK/capstone |
| [references/](references/README.md) | Curated official public Google Cloud documentation index |
| [INSTRUCTOR_GUIDE.md](INSTRUCTOR_GUIDE.md) | Delivery formats, pacing, module teaching notes, troubleshooting, and grading rubric |
| [infra/](infra/README.md) | Org-Policy Terraform (default Private Google Access notebook VPC + optional costly flags defaulting to `false`) + bootstrap/teardown CLIs |
| [studio/](studio/README.md) | 5-tab FastAPI Showcase Studio (`127.0.0.1:8092`, badged `LIVE GCP` / `OFFLINE PREVIEW`) |
| `adk_agents/` | 5 identifier-safe ADK `2.15.0` packages (`discovery_agent`, `enrichment_agent`, `conversational_analyst`, `guarded_analyst`, `capstone_workflow`) |
| `skills/` | 2 portable Agent Skills (`knowledge-catalog-governance`, `data-context-verifier`) |

## Related Workshops

- [BigQuery AI, ML & Unstructured Data](../bigquery-ai-ml-bigframes/README.md) — BigQuery generative SQL (`AI.*`), multimodal `ObjectRef`, BQML, and BigFrames.
- [BigQuery Graph](../bigquery-graph/README.md) — ISO GQL property graphs and `GRAPH_EXPAND`.
- [Google ADK Intermediate](../google-adk-intermediate/README.md) & [Google ADK Advanced](../google-adk-advanced/README.md) — deep ADK callbacks, state/memory, and declarative A2UI surfaces.
- [Math for AI Concept Index](../../learning/00-math-for-ai/concept_index.md) — foundational statistics, bootstrap CIs, and information-retrieval primers.

## Cleanup

```bash
uv run python infra/teardown_knowledge_catalog.py --all
terraform -chdir=infra destroy
```

Verify `remaining_active: 0` before closing your session. All tables in `kc_ai_workshop` also carry a 7-day automatic expiration TTL.

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0.
