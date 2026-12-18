# Module 06 — Skills, Reference Agent & Ecosystems

Module 06 turns Open Knowledge Format (OKF v0.3) from a passive documentation standard into an **operational agentic ecosystem**. Learners package deterministic OKF workflows as portable Apache-2.0 Agent Skills, engineer a safe **Google ADK `2.15.0`** enrichment agent (`okf_enricher`), harden external documentation ingestion against SSRF and DNS rebinding (`F-02`), pair narrative concepts with **Apache Ossie (`0.1.1`)** semantic models via constant-time `hmac.compare_digest` verification (`F-06`), and design compact OKF handoff packets across the broader portable and enterprise tool ecosystem.

**Workshop Hub:** [Open Knowledge Format (OKF v0.3) Workshop](../README.md) · **Lecture:** [Lecture 06](../lectures/06_skills_reference_agent_and_ecosystems.md) · **ADR:** [ADR-06](../architectures/06_adr_skills_ossie_and_ssrf_web_ingestion.md) · **Cheatsheet:** [Ecosystem, Security & FinOps](../cheatsheets/06_ecosystem_security_and_finops.md)

```mermaid
flowchart LR
    M5["Module 05: Knowledge Catalog & Remote MCP"] --> L61["06.1 Authoring & Installing Fresh Apache-2.0 OKF Skills"]
    L61 --> L62["06.2 Building okf_enricher with ADK 2.15.0 & Non-Shrinkage Guards"]
    L62 --> L63["06.3 IP-Pinned SSRF Web Fetcher & Apache Ossie 0.1.1 Pairing"]
    L63 --> L64["06.4 OKF Ecosystem Map, Data Agent Kit Bounds & Compact Handoffs"]
    L64 --> M7["Module 07: Security, Evaluation & Capstone"]
```

## Module Learning Objectives

1. **Author collision-free Apache-2.0 Agent Skills (`06.1`):** Package `skills/okf-bundle-author/` (`scripts/validate.py`) and `skills/okf-trust-consumer/` (`scripts/scan.py`) cleanly distinct from upstream `okf-generate`/`okf-consume`, install skills across coding agents (`agy plugin install`, Claude Code, Codex CLI), and configure explicit discovery (`AGENTS.md`, `llms.txt`, and non-standardized `.well-known/okf` convention).
2. **Build a guarded ADK `2.15.0` enrichment agent (`06.2`):** Inspect `adk_agents/okf_enricher/` with `_SHARD_SUFFIX_RE` BigQuery shard collapsing, `dry_run=True` default diffs, non-shrinkage protection (`# Schema`, `## Computation`, `sources`), zero fabricated `verified[]` entries, trivial-edit preservation, and `gemini-3.5-flash-lite` one-sentence `index.md` synthesis.
3. **Harden web ingestion & pair semantic models (`06.3`):** Enforce IP-pinned SSRF protection in `okf_lab/web_fetcher.py` (`https://` only, `ip.is_global` blocking CGNAT `100.64.0.0/10` and unwrapped IPv6 `::ffff:`/`sixtofour`/`teredo`, `follow_redirects=False` `<= 3` hops, `40 KB` streaming `iter_bytes()` cap) and verify Apache Ossie `0.1.1` two-stage semantic pairing via `hmac.compare_digest` on `data/ossie_model_sample/`.
4. **Navigate the OKF ecosystem & optimize handoffs (`06.4`):** Contrast portable tools (`okflint`, `OKF-Schema`, `perishables`, `okf-cli`, `okf-mcp`) against enterprise Knowledge Catalog / Data Agent Kit (`curate-context` capability bounds), and shrink multi-agent prompt overhead with compact structured OKF handoff packets.

## Lesson Directory

| Lesson | Core APIs & Security Controls | Key Fixtures & Packages | Files |
| :--- | :--- | :--- | :--- |
| **[06.1 — Authoring & Installing OKF Skills](./06.1_authoring_and_installing_okf_skills/README.md)** | `skills/okf-bundle-author/`, `skills/okf-trust-consumer/`, `validate_bundle`, `scan_bundle`, `YAML12SafeLoader` | `skills/*/SKILL.md`, `references/`, `scripts/{validate,scan}.py` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[06.2 — Building an OKF Enrichment Agent with ADK](./06.2_building_an_okf_enrichment_agent_with_adk/README.md)** | `adk_agents.okf_enricher.agent`, `plan_enrichment_write`, `summarize_directory_for_index`, `preview_index_regeneration`, `_SHARD_SUFFIX_RE` | `adk_agents/okf_enricher/`, `data/bundles/acme_retail_v03/` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[06.3 — Web Ingestion & Semantic Model Pairing (Ossie)](./06.3_web_ingestion_and_semantic_model_pairing_ossie/README.md)** | `validate_ip_is_global`, `resolve_and_pin_host`, `fetch_url_safe` (`F-02`), `verify_ossie_model_hash` (`hmac.compare_digest`, `F-06`) | `data/ossie_model_sample/{acme_retail.ossie.yaml,gross-margin-ossie.md}` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[06.4 — Ecosystem Tools, MCP & Handoff Patterns](./06.4_ecosystem_tools_mcp_and_handoff_patterns/README.md)** | `okf.md/ecosystem-map`, `pack_context_budget`, `estimate_gemini_cost_usd`, Data Agent Kit bounds, structured OKF handoffs | `data/bundles/acme_retail_v03/`, `okf_lab/pricing.json` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |

## Quick Offline Verification Commands

Run every Module 06 demonstration offline (`--dry-run`, zero GCP charges, zero external network calls):

```bash
cd workshops/open-knowledge-format
uv run python 06_skills_reference_agent_and_ecosystems/06.1_authoring_and_installing_okf_skills/demo.py --dry-run
uv run python 06_skills_reference_agent_and_ecosystems/06.2_building_an_okf_enrichment_agent_with_adk/demo.py --dry-run
uv run python 06_skills_reference_agent_and_ecosystems/06.3_web_ingestion_and_semantic_model_pairing_ossie/demo.py --dry-run
uv run python 06_skills_reference_agent_and_ecosystems/06.4_ecosystem_tools_mcp_and_handoff_patterns/demo.py --dry-run
```

## Official Documentation Links

| Topic | Official Reference |
| :--- | :--- |
| OKF Skills & FAQ | [OKF Skills (`okf.md/skill`)](https://okf.md/skill) · [OKF FAQ (`okf.md/faq`)](https://okf.md/faq) |
| OKF Ecosystem Map & Tools | [OKF Ecosystem Map (`okf.md/ecosystem-map`)](https://okf.md/ecosystem-map) · [OKF Tools (`okf.md/tools`)](https://okf.md/tools) |
| Upstream Reference Agent & Ossie | [`src/reference_agent/`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/agent.py) · [`usecases/ossie/README.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/usecases/ossie/README.md) |
| Data Agent Kit Context Curation | [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
