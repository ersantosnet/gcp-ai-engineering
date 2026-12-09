# 00 — Gold-Standard Workshop Blueprint: Governed Context Fabric for AI

**Status:** Accepted  
**Owner:** Eri Santos  
**Scope:** Full 9-module, 34-lesson Knowledge Catalog & Conversational AI architecture

## Context & Problem Statement

Organizations adopting natural-language analytics and autonomous AI agents hit a predictable wall: foundation models write syntactically valid GoogleSQL that returns **wrong, stale, expensive, or unauthorized answers** because raw table schemas lack business definitions, certification status, freshness guarantees, join contracts, and sensitivity classifications.

This blueprint establishes **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)** as the single governed metadata and context fabric feeding four downstream consumption surfaces:

1. **BigQuery Conversational Analytics (`geminidataanalytics` `v1`)**
2. **Looker Core & Gemini in Looker**
3. **Gemini Enterprise Assistant, Agent Registry & Agent Gateway**
4. **Google ADK `2.15.0` Agents (`adk_agents/`) & Hosted Remote MCP**

## Reference System Topology

```mermaid
flowchart LR
    subgraph Sources["Enterprise Data & Metadata Sources"]
        BQ["BigQuery kc_ai_workshop<br/>(4 Verticals · 7-Day TTL)"]
        GCS["GCS knowledge_signals/<br/>(SOP PDFs & Markdown)"]
        EXT["Cross-Cloud & BI<br/>(dbt · Unity · Horizon · SAP BDC · Looker)"]
    end

    subgraph Fabric["Google Cloud Knowledge Catalog (M01-M05)"]
        CORE["Universal Catalog<br/>Entries · AspectTypes · Search · lookup_context"]
        SEM["Semantic & OKF v0.2 Layer<br/>Glossaries · schema-join · Context Sets"]
        TRUST["Health & Provenance<br/>Profiling · Auto DQ · DATA_DOCUMENTATION · Lineage"]
        GOV["Domains, Products & Feeds<br/>DataDomain · DataProduct · metadataFeeds · DataPolicy"]
    end

    subgraph Serving["Serving & Agent Runtime (M06-M09)"]
        MCP["3 Remote MCP Endpoints<br/>(15 Unique Tools · Stateless)"]
        CA["Conversational Analytics<br/>Chat v1 (BQ/Looker) · QueryData v1beta (6 DBs)"]
        GE["Gemini Enterprise<br/>Toggle · OAuth 2.1/2.0 · Gateway · CheckGrounding"]
        ADK["ADK 2.15 Workflow<br/>adk_agents/ + 3-Layer Safety Gate"]
        OBS["FinOps & Eval<br/>agent_events · billableTokenUsage · Bootstrap CIs"]
    end

    BQ & GCS & EXT --> CORE
    CORE <--> SEM & TRUST & GOV
    SEM & TRUST & GOV --> MCP
    MCP --> CA & GE & ADK
    CA --> GE --> ADK --> OBS
```

## Key Architectural Invariants

1. **Three-Plane Location Separation:** LLM calls target `global` (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`); GCS, Cloud DLP v2, and Regional Model Armor REP target `us-central1`; BigQuery and `@bigquery` entries target `US` / `us`.
2. **Project-Owned Synthetic Estate:** `kc_ai_workshop` (`7-day` TTL, `<= 500` rows/table, 100% synthetic non-PHI) exists because custom `AspectType`s, `EntryLink`s, Glossaries, and Auto DQ scans cannot attach to read-only `bigquery-public-data` tables.
3. **Hybrid Executable Profile:** Five-badge `.ipynb` notebooks (`Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `BigQuery Studio`, `GitHub`) coexist with standalone `.py`/`.sql` CLIs and five **identifier-safe** `adk_agents/*` packages so ADK `2.15.0` `NestedAgentLoader` works cleanly without dotted folder failures.
4. **Live-First, Zero-Fake Lessons:** `kc_ai_lab/` deliberately excludes any `offline.py` simulator. Every lesson supports `--print-plan`/`--dry-run` for zero-cost offline validation and runs live against GCP APIs by default. Studio's `preview_fixtures.py` is strictly isolated for the visibly badged `OFFLINE PREVIEW` UI.
5. **Defense-in-Depth Provisioning Split:** Layer 1 Metadata Gate (`0 B`) -> Layer 2 Cloud DLP v2 (`kc-ai-workshop-dlp-deid` in Terraform) -> Layer 3 Regional Model Armor REP (`kc-ai-workshop-ma-guard` in Python SDK `bootstrap_knowledge_catalog.py`, tracked in `fcntl.flock`-synchronized `.kc_ai_lab_state.json`; global floor settings untouched).
6. **Zero-Content Telemetry:** `.env.example` sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`.
7. **Org-Policy Compliance:** Both Terraform providers set `user_project_override = true` and `billing_project = var.project_id`; shared APIs set `disable_on_destroy = false`; GCS enforces UBLA + `public_access_prevention = "enforced"`; zero static service account JSON keys; `create_notebook_network = true` provisions a \$0/month Private Google Access VPC/subnet (`kc-ai-pga-vpc` / `kc-ai-pga-subnet`) with opt-in subnet-scoped Cloud NAT (`enable_network_pga = false`); all 8 optional costly flags default to `false`.

## Boundary with Companion Workshops

- Generative SQL (`AI.*`), multimodal `ObjectRef`, BQML, and BigFrames live in `workshops/bigquery-ai-ml-bigframes/`.
- ISO GQL property graphs live in `workshops/bigquery-graph/`.
- Core ADK callback mechanics and declarative A2UI rendering live in `workshops/google-adk-intermediate/` and `workshops/google-adk-advanced/`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
