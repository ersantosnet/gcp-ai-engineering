# Open Knowledge Format (OKF) v0.3 — Portable AI Knowledge, Attested Computations & Knowledge Catalog

Cloud-native, live-first hands-on workshop teaching the **Open Knowledge Format (OKF) v0.3** specification (`okf.md` and `open-knowledge-format/open-knowledge-format`) from first principles through deterministic **Attested Computations**, dual **Google Cloud Knowledge Catalog** integration (**GA Path A** and **Preview Path B**), portable Agent Skills, **Google ADK `2.15.0`** multi-agent workflows, fail-closed content safety, and quantitative ablation evaluation.

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Scope & Design:** **7 Modules · 28 Lessons · 29 Five-Badge Notebooks** (Colab, Colab Enterprise, Vertex AI Workbench, BigQuery Studio, and GitHub), pure-Python **`okf_lab/`** runtime package (`17` modules + dated `pricing.json`), **`4` separated identifier-safe ADK `2.15.0` packages** under `adk_agents/`, **`2` freshly authored Apache-2.0 Agent Skills** (`okf-bundle-author`, `okf-trust-consumer`), Org-Policy Terraform + lifecycle CLIs (`infra/`), an offline zero-CDN SVG graph viewer (`viz.html`), and a **100-point anti-cheater capstone grader** (`07.4/grade.py`).

## Why Open Knowledge Format (OKF) v0.3?

Enterprise AI agents routinely fail before issuing a single query or recommendation: business definitions sit trapped inside monolithic prompts, outdated metrics circulate without expiry timestamps, unverified LLM summaries masquerade as human-reviewed policy, and agents invent SQL joins that silently drop cost components. OKF v0.3 solves this with plain Markdown files, strict YAML 1.2 frontmatter, and five first-class properties:

1. **Provenance & Objective Credibility:** Every concept records `generated` (`by`/`at`) and `sources[]` with verifiable signals (`author`, `usage_count`, `usage_window`, `last_modified`) and Markdown footnotes rather than opaque confidence scores.
2. **Derived Trust Tiers & Recency:** Trust (`human-reviewed`, `machine-confirmed`, `unverified`) is computed strictly from current `verified[]` entries (`verified[].at >= generated.at`), enforcing the `<scheme>:<id>` actor contract (`team:` yields `machine-confirmed`, never `human-reviewed`) and the trivial-edit rule.
3. **Explicit Freshness & Lifecycle Forwarding:** Absolute RFC 3339 `stale_after` dates fail non-fresh when expired or malformed, while `status` (`stable`, `draft`, `deprecated`) and cycle-safe `superseded_by` links resolve conflicts deterministically across four precedence levels.
4. **Deterministic Attested Computations:** `type: Attested Computation` pairs parameterized SQL contracts with non-LLM `sql_equality` attesters that re-read authoritative BigQuery job metadata (`job.query`, `job.query_parameters`, `job.project`, `job.state == "DONE"`) and fail closed on dropped joins, swapped tables, or spoofed figures.
5. **Dual Enterprise Governance (Knowledge Catalog GA + Preview):** Publish portable OKF v0.3 bundles into Google Cloud Knowledge Catalog via **GA Path A** (`EntryGroup` `okf-retail-v03` + custom `AspectType` `okf-concept-v03` + bulk `metadataJobs` + `metadataFeeds`) or bridge losslessly to **Preview Path B** (`okf-retail-context-set`, `type="context-set"`), consumed over Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools) and local MCP Toolbox `v0.31.0+`.

### Curriculum Positioning

- **Complementing Workshop #11 ([AI-Native Harness Engineering](../ai-native-harness-engineering/README.md)):** `AGENTS.md` specifies *how an agent should act*, `SKILL.md` specifies *how to perform a task*, and **OKF v0.3** supplies *what exists and what the organization knows*.
- **Extending Workshop #13 ([Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents](../knowledge-catalog-conversational-ai/README.md)):** Workshop #13 introduces Knowledge Catalog Context Sets (`OKF v0.2`) in [Lesson 02.4](../knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md). Workshop #14 makes **OKF v0.3** the core subject and ships a lossless bidirectional `v0.2` to `v0.3` migrator (`okf_lab.migration`, Lesson `02.4`) alongside full GA and Preview Knowledge Catalog integration in Module `05`.

### Server-Free Architecture & CLI Safety Notice

This workshop intentionally ships **zero local HTTP or FastMCP servers**: there is no local FastAPI Showcase Studio (`127.0.0.1:8093`), no `mcp_server/okf_mcp.py`, and zero `fastapi`, `uvicorn`, or `fastmcp` dependencies in `pyproject.toml`. All interactive exploration runs via notebooks, pure-Python CLIs (`validate.py`, `scan.py`), the offline zero-CDN SVG viewer (`viz.html`), and `adk web`.

For MCP access, agents connect directly to Google Cloud's **`3` hosted Remote MCP endpoints (`15` unique tools)** (`https://dataplex.googleapis.com/mcp`, `https://dataplex.googleapis.com/mcp/data-products`, `https://datalineage.googleapis.com/mcp`) plus local **MCP Toolbox `v0.31.0+`** (`toolbox --prebuilt dataplex --stdio`, which exposes `search_aspect_types`).

> [!WARNING]
> **Scoped `@google-cloud/kcmd` Preview Only (Unscoped `kcmd` Collision):** Google Cloud's Preview Context Set CLI uses the scoped package **`@google-cloud/kcmd`**, which is completely unrelated to unscoped `kcmd` packages such as the GitHub TypeScript Apache Kafka CLI (`cengler/kcmd`). This workshop provides a **docs-only** `command_builder()` preview (`executed=False`) with zero auto-executed Node/npm subprocesses, zero unpinned `npx` invocations, and zero `curl` pipe-to-shell installers.

## End-to-End Architecture

```mermaid
flowchart TB
    subgraph L1["1. Portable OKF v0.3 Layer (Modules 01-04)"]
        BUNDLE["Synthetic Bundles (acme_retail_v03, legacy_v02_bundle, snapshots)"]
        SPEC["YAML 1.2 SafeLoader (1 MiB file cap, 64 KB frontmatter cap)"]
        TRUST["5 First-Class Properties (Provenance, Trust, Freshness, Lifecycle, Attestation)"]
        SCAN["Progressive-Disclosure Scanner (index.md, scan.py, offline SVG viz.html)"]
        ATT["Deterministic Attester (O(n) SQL Tokenizer + BigQuery job_id Re-Read)"]
        BUNDLE --> SPEC --> TRUST --> SCAN
        TRUST --> ATT
    end

    subgraph L2["2. Enterprise Knowledge Catalog Bridge (Module 05)"]
        PA["Path A (GA): EntryGroup okf-retail-v03 + AspectType okf-concept-v03"]
        BULK["metadataJobs JSONL IMPORT/EXPORT + metadataFeeds Pub/Sub + changeRequests"]
        PB["Path B (Preview): Context Set okf-retail-context-set (OKF v0.2)"]
        MIG["okf_lab.migration (Lossless OKF v0.2 <-> v0.3 Bridge)"]
        MCP["3 Hosted Remote MCP Endpoints (15 Tools) + MCP Toolbox stdio"]
        BUNDLE <-->|"catalog_bridge push/pull/diff"| PA
        PA <--> BULK
        BUNDLE <--> MIG
        MIG <-->|"read-only catalog.yaml + argv preview"| PB
        PA --> MCP
        PB --> MCP
    end

    subgraph L3["3. Skills, ADK 2.15 Agents & Safety Gates (Modules 06-07)"]
        SK["Fresh Apache-2.0 Skills (okf-bundle-author & okf-trust-consumer)"]
        ADK["4 Separated ADK 2.15.0 Packages (bundle_navigator, attested_analyst, okf_enricher, okf_capstone_workflow)"]
        SAFE["Fail-Closed 3-Layer Safety Gate (Trust Gate 0 B -> Cloud DLP v2 -> Regional Model Armor REP)"]
        EVAL["4-Tier Ablation (eval_golden_20.jsonl) + 100-pt Anti-Cheater Capstone grade.py"]
        SCAN --> SK --> ADK
        MCP --> ADK
        ATT --> SAFE
        ADK --> SAFE --> EVAL
    end
```

## Dual Knowledge Catalog Paths (GA Path A vs. Preview Path B)

| Attribute | Path A — Custom `okf-concept-v03` `AspectType` (GA) | Path B — Managed Context Sets (Preview) |
| :--- | :--- | :--- |
| **Launch Stage** | Core Dataplex / Knowledge Catalog APIs (`v1`) are **GA** (`requestBatchMetadataChange` is Preview). | **Preview** (`type="context-set"`). |
| **OKF Version** | Native **OKF v0.3** (`title`/`description`/`tags`/`resource` native + `type`/`generated`/`sources`/`verified`/`status`/`stale_after`/`superseded_by`/`x-*` on custom `okf-concept-v03`). | **OKF v0.2** (`agents.md`, `assets/`, `documents/concepts/`, `_links.yaml`, read-only tool-managed `catalog.yaml`). |
| **Resource Naming (`AIP-122`)** | Workshop uses uniform hyphens (`okf-retail-v03`, `okf-concept-v03`). Note: `entryGroupId` and `aspectTypeId` accept hyphens and underscores, whereas `entryLinkId`, `dataProductId`, and `dataAssetId` are strictly hyphens-only. | Uniform hyphenated `EntryGroup` (`okf-retail-context-set`, `type="context-set"`). |
| **Access Control** | `EntryGroup`-level IAM only (no entry-level ACLs; `roles/viewer` includes `entryGroups.export`). Segregate sensitivity tiers by `EntryGroup`. | Context Set roles (`contentCreator`, `contentViewer`, `contentUser` paired with `catalogViewer` for `entryLinks.get`, `contentEditor`, `contentAdmin` granted only to creator on first push). |
| **Sync Tooling** | Pure-Python `dataplex_v1.CatalogServiceClient` + bulk GCS JSONL `metadataJobs` (`1,500` write / `6,000` read req/min quotas). | Scoped `@google-cloud/kcmd` (docs-only `command_builder()` preview in this workshop), `curate-context`, and Knowledge Studio. |
| **Compliance Posture** | Inherits GA project controls (VPC-SC, CMEK, regional DRZ). | Preview Knowledge Studio and enrichment tasks **exclude** VPC-SC, CMEK, DRZ, **Access Transparency (AXT)**, and **Assured Workloads** (FedRAMP/CJIS/IL4-5/HIPAA). |

## Quickstart

```bash
# 1. Sync isolated Python 3.12+ virtual environment from repo root
uv sync --directory workshops/open-knowledge-format

cd workshops/open-knowledge-format

# 2. Configure project ID & inspect pre-flight compass
cp .env.example .env
# Edit .env and set GOOGLE_CLOUD_PROJECT=<your-project-id>

# 3. Run offline unit, security, ADK, anti-cheater, and immutable E2E tests (zero GCP charges)
PYTHONDONTWRITEBYTECODE=1 uv run pytest -q

# 4. Preview infrastructure bootstrap/teardown and any lesson script offline (--dry-run)
uv run python infra/bootstrap_okf.py --dry-run
uv run python infra/teardown_okf.py --dry-run
uv run python 01_foundations_and_spec_anatomy/01.1_why_okf_and_corpus_taxonomy/demo.py --dry-run
uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/grade.py --offline

# 5. Optional Live GCP: authenticate ADC, provision Org-Policy Terraform, and seed fixtures
# Add --no-launch-browser when running over SSH / Cloudtop
gcloud auth application-default login
gcloud auth application-default set-quota-project <your-project-id>

cp infra/terraform.tfvars.example infra/terraform.tfvars
# Edit infra/terraform.tfvars and set project_id = "<your-project-id>"
# For BigQuery Studio / Colab Enterprise on vmExternalIpAccess projects,
# also set enable_network_pga = true before applying (~$0.044/hr Cloud NAT; $0 after destroy)
terraform -chdir=infra init
terraform -chdir=infra apply
uv run python infra/bootstrap_okf.py

# 6. Optional: launch ADK Web UI over the 4 separated identifier-safe packages
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

> **Start Here:** Open [00_setup_and_open_knowledge_format_compass.ipynb](00_setup_and_open_knowledge_format_compass.ipynb) to validate ADC credentials, 3-plane location routing (`global` / `us-central1` / `US`), `COLAB_ENTERPRISE` runtime detection, server-free package hygiene, and offline tracked URL manifests. When running uploaded notebooks in **BigQuery Studio** or **Colab Enterprise** on `vmExternalIpAccess`-restricted projects, set **`enable_network_pga = true`** in `infra/terraform.tfvars` and run `terraform -chdir=infra apply` before uploading notebooks, then attach **`okf-pga-vpc`** / **`okf-pga-subnet`** (`10.44.0.0/24`, `` `$0/month` `` idle; opt-in Cloud NAT `` `~$0.044/hr` ``, `` `$0` `` after destroy) with **Enable public internet access** unchecked (see [infra/README.md](infra/README.md)).

## Notebook Parameters & Runtime Overrides

The table below summarizes notebook `# @param` inputs and process-environment overrides beyond the keys in [`.env.example`](.env.example).

| Parameter | Source | Default | Purpose |
| :--- | :--- | :--- | :--- |
| `PROJECT_ID` | Notebook Cell 2 `# @param` | `"[your-project-id]"` | Sets the active project ID for standalone cloud notebook sessions before `.env` or `os.environ` lookup. |
| `LOCATION` | Notebook Cell 2 `# @param` | `"global"` | Sets the Gemini 3/4 inference endpoint (`global`); regional governance stays anchored to `OKF_RESOURCE_REGION` (`us-central1`). |
| `GCP_PROJECT_ID`, `CLOUDSDK_CORE_PROJECT` | `.env` or `os.environ` | `""` | Fallback project-ID keys checked when `GOOGLE_CLOUD_PROJECT` is unset. |
| `GCP_AI_ENG_REPO_ROOT` | `os.environ` only | `""` | Overrides local repository root detection in notebook Cell 2 bootstrap. |
| `OKF_LAB_LEDGER_PATH` | `os.environ` only | `.okf_lab_state.json` | Relocates the `fcntl.flock`-synchronized resource ledger for parallel test or CI runs. |
| `DOTENV_PATH` | `os.environ` only | `.env` | Overrides the `.env` file path loaded by `okf_lab.config.load_dotenv_file()` (which strictly skips `.env.example`). |

- **Three-Plane Location Separation:** Always keep LLM inference on `GOOGLE_CLOUD_LOCATION=global` (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`), Knowledge Catalog / Cloud DLP v2 / Regional Model Armor REP / Pub/Sub / GCS on `OKF_RESOURCE_REGION=us-central1`, and BigQuery dataset `okf_workshop` on `OKF_BQ_LOCATION=US` (lowercase `us` in `@bigquery` system entry names).
- **Local Artifact Isolation:** All ephemeral artifacts (`.okf_lab_state.json*`, `receipts/`, `*.receipt.json`, `viz.html`, `.staging/`, `.env`, `.adk/`, Terraform state) are ignored strictly inside this workshop's local `.gitignore`.

## Curriculum Map (`7` Modules · `28` Lessons · `29` Five-Badge Notebooks)

Every lesson ships `README.md` (intuition-first narrative, Mermaid diagram, Break-It lab, and official documentation links), five-badge `demo.ipynb`, `--dry-run` `demo.py`, student starter `exercise.py`, and reference `solution.py`. SQL lessons `03.3`, `04.2`, and `05.3` include co-located `demo.sql`, and capstone lesson `07.4` includes the automated 100-point `grade.py` grader.

### Module 01 — [Foundations & Spec Anatomy](01_foundations_and_spec_anatomy/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `01.1` | [`01.1_why_okf_and_corpus_taxonomy`](01_foundations_and_spec_anatomy/01.1_why_okf_and_corpus_taxonomy/README.md) | Plain Markdown + YAML vs. monolithic prompts, open type system (`type` sole required key), 5 properties, non-goals, positioning vs. `AGENTS.md` and `SKILL.md` |
| `01.2` | [`01.2_bundle_directory_layout_and_file_classification`](01_foundations_and_spec_anatomy/01.2_bundle_directory_layout_and_file_classification/README.md) | Bundle root markers, reserved `index.md` / `log.md`, concept vs. non-concept `.md` (`W120`), assets, dot-segments, `os.path.commonpath` symlink & `/bundle-evil` containment |
| `01.3` | [`01.3_yaml_1_2_frontmatter_and_rfc3339_rules`](01_foundations_and_spec_anatomy/01.3_yaml_1_2_frontmatter_and_rfc3339_rules/README.md) | YAML 1.2 core schema (`SafeLoader` stripping PyYAML 1.1 `yes`/`no`/`on`/`off`), dual caps (`1 MiB` file / `64 KB` frontmatter), duplicate-key & alias-bomb rejection, RFC 3339 timestamps, `x-<producer>-<name>` extensions |
| `01.4` | [`01.4_file_relative_paths_and_index_log_conformance`](01_foundations_and_spec_anatomy/01.4_file_relative_paths_and_index_log_conformance/README.md) | File-relative vs. leading-`/` bundle-root link resolution (percent-decoding, no wikilinks), root vs. frontmatter-free subdirectory `index.md`, newest-first `log.md` |

### Module 02 — [Provenance, Trust, Freshness & Lifecycle](02_provenance_trust_freshness_and_lifecycle/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `02.1` | [`02.1_provenance_credibility_signals_and_footnotes`](02_provenance_trust_freshness_and_lifecycle/02.1_provenance_credibility_signals_and_footnotes/README.md) | `sources[]` provenance, objective credibility signals (`author`, `usage_count` + `usage_window`, `last_modified`), Markdown `[^id]` footnotes |
| `02.2` | [`02.2_actor_schemes_and_trust_tier_derivation`](02_provenance_trust_freshness_and_lifecycle/02.2_actor_schemes_and_trust_tier_derivation/README.md) | `<scheme>:<id>` actors (`human:`, `team:`, `process:`, `<producer>/<version>`), why `team:` yields `machine-confirmed`, trivial-edit rule, recency filter `verified[].at >= generated.at` (`I204`) |
| `02.3` | [`02.3_freshness_staleness_and_lifecycle_forwarding`](02_provenance_trust_freshness_and_lifecycle/02.3_freshness_staleness_and_lifecycle_forwarding/README.md) | Absolute `stale_after` RFC 3339 checks (malformed fails non-fresh), `status` (`stable`/`draft`/`deprecated`/unknown), cycle-safe `superseded_by` forwarding, non-standard keys |
| `02.4` | [`02.4_conflict_resolution_and_v02_to_v03_migration`](02_provenance_trust_freshness_and_lifecycle/02.4_conflict_resolution_and_v02_to_v03_migration/README.md) | 4-level conflict precedence (`status` -> trust tier -> freshness -> `generated.at`), lossless `OKF v0.2` to `v0.3` migration across `legacy_v02_bundle/` and `acme_retail_v02_context_set/` |

### Module 03 — [Validation, Scanning & Reference Bundles](03_validation_scanning_and_reference_bundles/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `03.1` | [`03.1_spec_validation_and_ci_gates`](03_validation_scanning_and_reference_bundles/03.1_spec_validation_and_ci_gates/README.md) | Deterministic `validate.py` (`E*` / `W120` / `I204`, `--json`, `--strict`), `okflint` tiers (`Core`, `Profile`, `Hygiene`), `OKF-Schema`, `okf-cli` rule taxonomy |
| `03.2` | [`03.2_progressive_disclosure_and_bundle_scanning`](03_validation_scanning_and_reference_bundles/03.2_progressive_disclosure_and_bundle_scanning/README.md) | Level-by-level `index.md` hopping (`0` embedding latency), 7-flag `scanner.py` CLI (`--type`, `--tag`, `--grep`, `--current`, `--stale`, `--deprecated`, `--unverified`), greedy soft `context_budget` packing |
| `03.3` | [`03.3_dissecting_real_world_bundles_and_bigquery_sharding`](03_validation_scanning_and_reference_bundles/03.3_dissecting_real_world_bundles_and_bigquery_sharding/README.md) | *(Includes `demo.sql`)* Bundled snapshots (`acme_retail` 4-component COGS, `ga4` `_TABLE_SUFFIX` & `UNNEST(event_params)`, `crypto_bitcoin` Satoshi & `BIP-0030`, `stackoverflow` `2022-11-25` archive) |
| `03.4` | [`03.4_static_graph_visualization_and_impact_analysis`](03_validation_scanning_and_reference_bundles/03.4_static_graph_visualization_and_impact_analysis/README.md) | Zero-CDN offline SVG + vanilla JS `viz.html` (strict CSP `<meta>`, escaped JSON, `https://` + in-bundle relative URI allowlist, DOM-safe rendering) + blast-radius & orphan analysis |

### Module 04 — [Attested Computations & Runtime Verification](04_attested_computations_and_runtime_verification/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `04.1` | [`04.1_attested_computation_contract_design`](04_attested_computations_and_runtime_verification/04.1_attested_computation_contract_design/README.md) | Sole normative type `type: Attested Computation`, `runtime`, typed `parameters`, inline `## Computation` vs. external path, `executor`, `attester`, inspect-only `python` runtime declarations |
| `04.2` | [`04.2_safe_bigquery_parameterized_execution`](04_attested_computations_and_runtime_verification/04.2_safe_bigquery_parameterized_execution/README.md) | *(Includes `demo.sql`)* `run-on-bq` executor: BigQuery named `@param` (zero interpolation), strict identifier regex, `useLegacySql: false`, `okf_concept` label, `maximum_bytes_billed >= 50 MiB`, ephemeral `receipts/` |
| `04.3` | [`04.3_deterministic_attesters_and_provenance_fidelity`](04_attested_computations_and_runtime_verification/04.3_deterministic_attesters_and_provenance_fidelity/README.md) | Non-LLM `sql_equality` attester with `O(n)` finite-state GoogleSQL tokenizer (`<= 64 KB`), authoritative `job.query`/`job.query_parameters`/`job.project`/`job.state == "DONE"` re-read, fail-closed `{ ok, reason }` |
| `04.4` | [`04.4_fail_closed_break_it_adversarial_attestation`](04_attested_computations_and_runtime_verification/04.4_fail_closed_break_it_adversarial_attestation/README.md) | 6 Break-It attacks: dropped COGS `LEFT JOIN`, table swap, extra `WHERE`, spoofed display figure, comment/quote/semicolon smuggling, and `100 KB` ReDoS payload |

### Module 05 — [Knowledge Catalog Integration & Sync](05_knowledge_catalog_integration_and_sync/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `05.1` | [`05.1_okf_to_knowledge_catalog_architecture_and_mapping`](05_knowledge_catalog_integration_and_sync/05.1_okf_to_knowledge_catalog_architecture_and_mapping/README.md) | GA Path A (`okf-concept-v03`, `Aspect.data` `120 KB` / `overview.content` `100 KiB`) vs. Preview Path B (`okf-retail-context-set`), Preview compliance gate (VPC-SC, CMEK, DRZ, AXT, Assured Workloads) |
| `05.2` | [`05.2_bidirectional_sync_kcmd_and_connector_workflows`](05_knowledge_catalog_integration_and_sync/05.2_bidirectional_sync_kcmd_and_connector_workflows/README.md) | Idempotent pure-Python `dataplex_v1` `push`/`pull`/`diff` + orphan detection (`1,500` write / `6,000` read req/min quotas), docs-only `@google-cloud/kcmd` `command_builder()` preview, Knowledge Studio caps |
| `05.3` | [`05.3_lookup_context_glossaries_and_entry_links`](05_knowledge_catalog_integration_and_sync/05.3_lookup_context_glossaries_and_entry_links/README.md) | *(Includes `demo.sql`)* `searchEntries` -> `lookupContext` (`<= 10` entries) -> `entries.get`, Glossaries, `schema-join` & `definition` `EntryLink`s, Data Products, IAM Break-It (`roles/viewer` export, creator-only `contentAdmin`, async `@bigquery` lag) |
| `05.4` | [`05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests`](05_knowledge_catalog_integration_and_sync/05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/README.md) | Bulk GCS JSONL `metadataJobs` (empty-file `FULL` wipe block + allowlist), Pub/Sub `metadataFeeds` (`10 min` delay), `DATA_DOCUMENTATION` `DataScan`, batched `changeRequests` (`<= 250` ops), 3 hosted Remote MCP endpoints (`15` tools) + MCP Toolbox `search_aspect_types` |

### Module 06 — [Skills, Reference Agent & Ecosystems](06_skills_reference_agent_and_ecosystems/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `06.1` | [`06.1_authoring_and_installing_okf_skills`](06_skills_reference_agent_and_ecosystems/06.1_authoring_and_installing_okf_skills/README.md) | Fresh Apache-2.0 teaching skills (`okf-bundle-author`, `okf-trust-consumer`) with thin `validate.py`/`scan.py` wrappers, cross-platform installation, discovery (`AGENTS.md`, `llms.txt`, non-standardized `.well-known/okf` convention) |
| `06.2` | [`06.2_building_an_okf_enrichment_agent_with_adk`](06_skills_reference_agent_and_ecosystems/06.2_building_an_okf_enrichment_agent_with_adk/README.md) | Building `okf_enricher` in ADK `2.15.0`: `BigQuerySource` sharding walker, `write_concept_doc` non-shrinkage guard (zero fabricated `verified` entries), `gemini-3.5-flash-lite` one-sentence `index.md` synthesizer (`--dry-run` default) |
| `06.3` | [`06.3_web_ingestion_and_semantic_model_pairing_ossie`](06_skills_reference_agent_and_ecosystems/06.3_web_ingestion_and_semantic_model_pairing_ossie/README.md) | IP-pinned SSRF-hardened streaming `web_fetcher.py` (`40 KB` cap, `is_global`, CGNAT `100.64.0.0/10` & `::ffff:` block, `follow_redirects=False`), Apache Ossie `0.1.1` two-stage semantic pairing (`hmac.compare_digest` on `sha256:`) |
| `06.4` | [`06.4_ecosystem_tools_mcp_and_handoff_patterns`](06_skills_reference_agent_and_ecosystems/06.4_ecosystem_tools_mcp_and_handoff_patterns/README.md) | OKF ecosystem map (`okf.md/ecosystem-map`: portable vs. enterprise layers), `okflint` / `OKF-Schema` / `perishables` / `okf-mcp`, Data Agent Kit bounds, compact OKF handoff packets |

### Module 07 — [Security, Evaluation & Capstone](07_security_evaluation_and_capstone/README.md)

| Lesson | Folder | Core Topics & Contracts |
| :---: | :--- | :--- |
| `07.1` | [`07.1_prompt_injection_and_content_safety_for_okf`](07_security_evaluation_and_capstone/07.1_prompt_injection_and_content_safety_for_okf/README.md) | Indirect prompt injection in external OKF Markdown, YAML frontmatter, skills, and web docs; spotlighting delimiters; fail-closed Layer 1 Trust Gate (`0 B`) -> Layer 2 Cloud DLP v2 -> Layer 3 Regional Model Armor REP |
| `07.2` | [`07.2_eval_ablation_and_finops_measurement`](07_security_evaluation_and_capstone/07.2_eval_ablation_and_finops_measurement/README.md) | Paired 4-tier ablation over `data/eval_golden_20.jsonl` (`T0`–`T3`): accuracy, unattested-claim rate, stale-citation rate, `okf_lab/pricing.py` + `pricing.json` (`90`-day staleness guard), paired bootstrap 95% CIs |
| `07.3` | [`07.3_end_to_end_adk_workflow_consumer`](07_security_evaluation_and_capstone/07.3_end_to_end_adk_workflow_consumer/README.md) | 4 separated ADK `2.15.0` packages (`bundle_navigator`, `attested_analyst` with `BigQueryToolset(WriteMode.BLOCKED)`, `okf_enricher`, `okf_capstone_workflow` direct `LlmAgent` edges with zero `AgentNode`) |
| `07.4` | [`07.4_capstone_challenge_and_anti_cheater_grader`](07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/README.md) | *(Includes `grade.py`)* 100-point (`R1`–`R5`, 20 pts each) anti-cheater capstone grader with `@functools.wraps` nonce-bearing spies, real `InMemoryRunner` trace verification, and teardown validation |

## Reference Hubs & Supporting Assets

| Hub / Asset | Contents |
| :--- | :--- |
| [00_setup_and_open_knowledge_format_compass.ipynb](00_setup_and_open_knowledge_format_compass.ipynb) | Five-badge root setup compass verifying ADC, 3-plane location routing, SDK versions, and offline tracked URL manifests |
| [lectures/](lectures/README.md) | `7` textbook-depth conceptual lecture chapters (one per module) |
| [architectures/](architectures/README.md) | Gold-standard workshop blueprint (`00`) plus `7` module Architecture Decision Records (`01`–`07`) |
| [cheatsheets/](cheatsheets/README.md) | `6` operator quick-reference matrices (YAML 1.2, trust/lifecycle, attestation, Path A vs. Path B IAM, quotas/MCP/CLI, ecosystem/security/FinOps) |
| [slides/](slides/README.md) | `3` Marp presentation decks: Day 1 (`M01`–`M02`), Day 2 (`M03`–`M05`), and Day 3 (`M06`–`M07`) |
| [references/](references/README.md) | Complete natural-link catalog of official OKF v0.3 and Google Cloud Knowledge Catalog public documentation |
| [INSTRUCTOR_GUIDE.md](INSTRUCTOR_GUIDE.md) | Delivery pacing (`1`/`2`/`3`-day tracks), troubleshooting playbook, teardown checklist, and `07.4/grade.py` rubric |
| [infra/](infra/README.md) | Org-Policy Terraform (`10.44.0.0/24` Private Google Access VPC, `force_destroy_bucket = false`, `okf-retail-v03`, `okf-concept-v03`, DLP v2) + `bootstrap_okf.py` and `teardown_okf.py` CLIs |
| [skills/okf-bundle-author/SKILL.md](skills/okf-bundle-author/SKILL.md) | Fresh Apache-2.0 authoring skill + thin `scripts/validate.py` CLI wrapper |
| [skills/okf-trust-consumer/SKILL.md](skills/okf-trust-consumer/SKILL.md) | Fresh Apache-2.0 trust-aware consumption skill + thin `scripts/scan.py` CLI wrapper |
| `adk_agents/` | `4` separated identifier-safe ADK `2.15.0` packages (`bundle_navigator`, `attested_analyst`, `okf_enricher`, `okf_capstone_workflow`) |
| `okf_lab/` | `17`-module pure-Python runtime engine + dated `pricing.json` (zero fake/offline helpers inside runtime code; all test doubles live in `tests/fakes.py`) |

## Related Workshops & Foundations

- [Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents](../knowledge-catalog-conversational-ai/README.md) — Deep dive into Google Cloud Knowledge Catalog, BigQuery Conversational Analytics, Looker Core, and Gemini Enterprise (including [Lesson 02.4 on OKF v0.2 Context Sets](../knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md)).
- [AI-Native Harness Engineering](../ai-native-harness-engineering/README.md) — Designing `AGENTS.md`, `SKILL.md`, hooks, and evaluation harnesses that pair cleanly with OKF v0.3 bundles.
- [Google ADK Intermediate](../google-adk-intermediate/README.md) and [Google ADK Advanced](../google-adk-advanced/README.md) — Deep ADK `2.15.0` callbacks, `Workflow` graphs, MCP integrations, and security plugins.
- [Math for AI Concept Index](../../learning/00-math-for-ai/concept_index.md) — Foundational statistics, paired bootstrap CIs, hashing sketches, probability, and numerical precision primers linked across lessons.

## Cleanup

```bash
cd workshops/open-knowledge-format

# 1. Tear down Python-provisioned resources (preserves shared okf-concept-v03 by default)
uv run python infra/teardown_okf.py --all
# Add --include-shared-aspect if you also want to remove the shared okf-concept-v03 AspectType

# 2. Verify zero active ledger entries remain
uv run python infra/teardown_okf.py --dry-run

# 3. Destroy Terraform-managed infrastructure (opt-in force_destroy_bucket=true clears non-empty staging bucket)
terraform -chdir=infra destroy -var="force_destroy_bucket=true"
```

All tables created in BigQuery dataset `okf_workshop` also carry a 7-day automatic expiration TTL, and staging objects under `tmp/`, `exports/`, `metadata_jobs/`, and `staging/` expire automatically after 14 days.

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0.
