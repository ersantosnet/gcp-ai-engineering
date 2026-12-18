# 00 — Gold-Standard Workshop Blueprint: Portable AI Knowledge & Enterprise Governance

**Status:** Accepted · **Owner:** Eri Santos · **Scope:** Full 7-module, 28-lesson (`29` five-badge `.ipynb` notebooks) Open Knowledge Format (OKF) v0.3 & Google Cloud Knowledge Catalog architecture

## Context & Problem Statement

AI coding agents and enterprise analytics assistants routinely misinterpret schemas, silently drop cost components from KPI calculations, cite stale policy pages, or invent non-existent joins when fed raw DDL or monolithic system prompts. Organizations need a **vendor-neutral, Git-native knowledge layer** that travels effortlessly across laptops, CI pipelines, and cloud runtimes while carrying explicit provenance, trust tiers, freshness deadlines, lifecycle forwarding, and runtime computation attestation.

This blueprint defines the end-to-end architecture for **Workshop #14 (`workshops/open-knowledge-format/`)**, combining the portable **Open Knowledge Format (OKF) v0.3** layer with both **GA** and **Preview** **Google Cloud Knowledge Catalog** integration paths, four least-privilege **Google ADK `2.15.0`** agent packages, and fail-closed defense-in-depth safety gates.

## Reference System Topology

```mermaid
flowchart TB
    subgraph L1["Layer 1: Portable OKF v0.3 Core (Modules 01-04)"]
        BUNDLE["Synthetic Bundles: acme_retail_v03 and legacy_v02_bundle"]
        PARSE["YAML 1.2 SafeLoader with 1 MiB File and 64 KB Frontmatter Caps"]
        TRUST["Five First-Class Properties: Provenance, Trust, Freshness, Lifecycle, Attestation"]
        SCAN["Progressive-Disclosure Scanner, index.md and Offline SVG viz.html"]
        ATT["Deterministic O(n) SQL Tokenizer and BigQuery job_id Attester"]
        BUNDLE --> PARSE --> TRUST --> SCAN
        TRUST --> ATT
    end

    subgraph L2["Layer 2: Enterprise Knowledge Catalog Bridge (Module 05)"]
        PATHA["GA Path A: EntryGroup okf-retail-v03 and AspectType okf-concept-v03"]
        BULK["metadataJobs JSONL, Pub/Sub metadataFeeds and changeRequests"]
        PATHB["Preview Path B: Context Set okf-retail-context-set"]
        MIG["okf_lab.migration: Lossless OKF v0.2 and v0.3 Bridge"]
        MCP["Three Hosted Remote MCP Endpoints (15 Tools) and MCP Toolbox"]
        BUNDLE --> PATHA
        PATHA --> BULK
        BUNDLE --> MIG
        MIG --> PATHB
        PATHA --> MCP
        PATHB --> MCP
    end

    subgraph L3["Layer 3: Skills, ADK 2.15 Agents and Safety Gates (Modules 06-07)"]
        SKILLS["Fresh Apache-2.0 Skills: okf-bundle-author and okf-trust-consumer"]
        ADK["Four ADK 2.15 Packages: bundle_navigator, attested_analyst, okf_enricher, okf_capstone_workflow"]
        SAFE["Fail-Closed Gate: Layer 1 Trust Gate -> Layer 2 Cloud DLP v2 -> Layer 3 Model Armor REP"]
        EVAL["4-Tier Ablation (eval_golden_20.jsonl) and 100-pt Anti-Cheater Grader"]
        SCAN --> SKILLS --> ADK
        MCP --> ADK
        ATT --> SAFE
        ADK --> SAFE --> EVAL
    end
```

## Key Architectural Invariants

1. **Server-Free Architecture:** The workshop ships **zero** local FastMCP server (`mcp_server/okf_mcp.py`) and **zero** local FastAPI Showcase Studio web server (`fastapi`, `uvicorn`, and `fastmcp` are omitted from `pyproject.toml`). Interactive graph exploration relies on a zero-CDN offline SVG `viz.html` viewer (`okf_lab/viewer.py`), while MCP relies on Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools, `MCP-Protocol-Version: 2026-07-28`), local MCP Toolbox `v0.31.0+` (`search_aspect_types`), and docs-only `@google-cloud/kcmd` preview helpers.
2. **Pure Runtime Package Isolation:** `okf_lab/` contains `17` pure-Python runtime modules plus `__init__.py` and `pricing.json`. Neither `okf_lab/offline.py` nor `okf_lab/fakes.py` exists; all deterministic offline test doubles (`FakeBigQueryClient`, `FakeDataplexCatalogClient`, `NonceDlpSpy`, `FakeModelArmorClient`, `FakeDnsResolver`, `FakeHttpxTransport`, `ScriptedLlm`) live strictly inside `tests/fakes.py`.
3. **Three-Plane Location Separation:**
   - **Global AI Plane (`global`):** Active Gemini models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) with dual `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` routing.
   - **Regional Control & Safety Plane (`us-central1`):** Custom `EntryGroup` `okf-retail-v03`, shared `AspectType` `okf-concept-v03`, Pub/Sub topic `okf-metadata-feeds`, GCS bucket `<project_id>-okf-workshop`, Cloud DLP v2 de-identification template `okf-workshop-dlp-deid`, and Regional Model Armor REP endpoint `modelarmor.us-central1.rep.googleapis.com` (`okf-workshop-ma-guard`).
   - **BigQuery Storage Plane (`US` / `us`):** Synthetic dataset `okf_workshop` (`7-day` TTL) and lowercase `us` Dataplex `@bigquery` system entry paths.
4. **Org-Policy Compliant Terraform (`infra/`):**
   - Providers `google` and `google-beta` enforce `user_project_override = true` and `billing_project = var.project_id`; shared APIs set `disable_on_destroy = false`.
   - Zero `google_service_account_key` resources and zero grants of `allUsers`, `allAuthenticatedUsers`, `roles/owner`, `roles/compute.networkAdmin`, `roles/dataplex.entryGroupOwner`, or `roles/dataplex.entryOwner`.
   - Disjoint Private Google Access subnet `10.44.0.0/24` (`okf-pga-vpc` / `okf-pga-subnet`, `$0/month` idle), opt-in Cloud NAT (`enable_network_pga = false`, `~$0.044/hr` when enabled), `enable_vpc_flow_logs = false`, `enable_budget_alert = false`, `force_destroy_bucket = false`, and subnet-scoped `roles/compute.networkUser` on optional `active_principal_member`.
5. **Workshop-Local `.gitignore` & Zero-Content Telemetry:** Local state ledgers (`.okf_lab_state.json*`), ephemeral execution receipts (`receipts/`, `*.receipt.json`), generated `viz.html`, `.staging/`, `.env*`, `.adk/`, and Terraform state stay confined to `workshops/open-knowledge-format/.gitignore`. `.env.example` sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`.
6. **Upfront Immutable Acceptance Verification:** `tests/e2e/test_okf_e2e.py` is SHA-256-sealed in `tests/e2e/MANIFEST.sha256`, and `07.4/grade.py` grades student solutions with nonce-bearing stateful spies (`@functools.wraps`) and real ADK `InMemoryRunner` execution.

## Positioning Within the Curriculum

| Companion Workshop | Shared Boundary | Distinct Ownership of Workshop #14 |
| :--- | :--- | :--- |
| [AI-Native Harness Engineering](../../ai-native-harness-engineering/README.md) | `AGENTS.md` defines *how to act*; `SKILL.md` defines *how to execute a task*. | OKF v0.3 defines *what exists and what we know*, with verifiable trust tiers and computation contracts. |
| [Knowledge Catalog & Conversational AI](../../knowledge-catalog-conversational-ai/README.md) | [Lesson 02.4](../../knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md) introduces Preview OKF v0.2 Context Sets. | Workshop #14 makes **OKF v0.3** the core curriculum, adding lossless `v0.2`↔`v0.3` migration, GA Path A `okf-concept-v03`, deterministic SQL attestation, Ossie pairing, and standalone skills. |

## Security Controls Summary (`F-01`–`F-08`)

| Control ID | Surface | Enforced Invariant |
| :---: | :--- | :--- |
| `F-01` | `.gitignore` | Blocks accidental commit of `.okf_lab_state.json*`, `receipts/`, `*.receipt.json`, `viz.html`, `.staging/`, `.env*`, `.adk/`, and Terraform state. |
| `F-02` | `okf_lab/web_fetcher.py` | Requires `ip.is_global` (blocking CGNAT `100.64.0.0/10` and unwrapped IPv6 `::ffff:`/`sixtofour`/`teredo`), pins peer IP on outbound request, `follow_redirects=False` (`<= 3` hops), `5s`/`10s` timeouts, `40 KB` `iter_bytes()` cap. |
| `F-03` | `okf_lab/parser.py`, `paths.py` | `os.path.commonpath` symlink & sibling-prefix (`/bundle-evil`) containment, dot-segment blocking, `1 MiB` file / `64 KB` frontmatter caps, YAML 1.2 boolean resolver stripping, duplicate-key / alias-bomb / tag rejection, cycle-safe `superseded_by`. |
| `F-04` | `adk_agents/`, `okf_lab/safety.py` | Four least-privilege ADK packages, `WriteMode.BLOCKED`, spotlighting delimiters, fail-closed `Layer 1 Trust Gate -> Layer 2 Cloud DLP v2 -> Layer 3 Regional Model Armor REP` over serialized non-`dict` payloads. |
| `F-05` | `okf_lab/viewer.py` | Zero-CDN offline SVG `viz.html`, strict CSP `<meta>`, escaped embedded JSON (`\u003c`/`\u003e`/`\u0026`/`\u2028`/`\u2029`), `https://` + in-bundle relative URI allowlist, DOM-safe `createElementNS`/`textContent`, zero native browser alerts. |
| `F-06` | `okf_lab/attestation.py`, `catalog_bridge.py` | `O(n)` finite-state GoogleSQL tokenizer (`<= 64 KB`), strict identifier allowlists, authoritative BigQuery job re-read, `hmac.compare_digest` for Ossie hashes, inspect-only `python` runtime, `INFORMATION_SCHEMA` and cross-project FQN guards. |
| `F-07` | `catalog_bridge.py`, docs | Docs-only `command_builder()` preview (zero `subprocess` execution of `kcmd`/`npm`/`npx`), explicit warning against unrelated unscoped `kcmd` / `cengler/kcmd` Kafka CLI, zero piped shell installers or unpinned `npx`. |
| `F-08` | `metadataJobs`, `infra/`, CI | Empty-file `FULL` wipe block + explicit allowlist, `force_destroy_bucket = false`, least-privilege IAM, and CI job `permissions: { contents: read }`. |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
