# Lecture 06 — Agent Skills, Enrichment Agents, Apache Ossie & Ecosystems

**Module:** [06 — Skills, Reference Agent & Ecosystems](../06_skills_reference_agent_and_ecosystems/README.md) · **Companion Labs:** `06.1`–`06.4` · **ADR:** [ADR-06](../architectures/06_adr_skills_ossie_and_ssrf_web_ingestion.md) · **Cheatsheet:** [06 — Ecosystem, Security & FinOps](../cheatsheets/06_ecosystem_security_and_finops.md) · **Estimated Study Time:** 60 minutes

An open specification succeeds only when agents can discover, author, enrich, and consume it safely without human babysitting — and when it interops cleanly with existing semantic layers and tool ecosystems. This chapter builds two collision-free Apache-2.0 Agent Skills (`okf-bundle-author` and `okf-trust-consumer`), engineers an ADK `2.15.0` enrichment agent (`okf_enricher`) with non-shrinkage and `--dry-run` guards, hardens web documentation ingestion against SSRF and DNS rebinding (`F-02`), pairs OKF narratives with **Apache Ossie (`0.1.1`)** semantic models via constant-time `hmac.compare_digest` hashing, and maps the portable versus enterprise OKF ecosystem.

## Learning Objectives

After studying this chapter and completing Lessons `06.1` through `06.4`, you will be able to:

1. Author and package clean Apache-2.0 Agent Skills (`skills/okf-bundle-author/` and `skills/okf-trust-consumer/`) backed by deterministic Python wrappers (`validate.py`, `scan.py`), and apply accurate discovery conventions (including `.well-known/okf` as a non-standardized community convention).
2. Implement the `okf_enricher` ADK `2.15.0` agent with BigQuery sharding discovery (`_SHARD_SUFFIX_RE`), `--dry-run` default writes, non-shrinkage guards (`# Schema`, `sources`), zero fabricated `verified` entries, and `gemini-3.5-flash-lite` `index.md` synthesis.
3. Defend web ingestion against SSRF, CGNAT/IPv6 bypasses, DNS rebinding, redirect chains, and OOM payloads using IP-pinned streaming `okf_lab/web_fetcher.py` (`40 KB` `iter_bytes()` cap), and verify Apache Ossie `0.1.1` semantic models with `hmac.compare_digest`.
4. Navigate the OKF ecosystem map (`okf.md/ecosystem-map`), identify Data Agent Kit (`curate-context`) capability bounds, and cut multi-agent token latency with compact OKF handoff packets.

## First-Principles Mental Model

Separating **procedural instructions (`SKILL.md`)** from **deterministic enforcement scripts (`validate.py`, `scan.py`)** and **bounded ingestion tools (`web_fetcher.py`, `okf_enricher`)** ensures the LLM never invents file validation logic or fetches arbitrary internal URLs.

```mermaid
flowchart LR
    BQ["BigQuery Metadata (_SHARD_SUFFIX_RE)"] --> ENR["ADK okf_enricher (dry_run=True, Non-Shrinkage Guard)"]
    WEB["External Docs (HTTPS Only)"] --> SSRF["IP-Pinned web_fetcher.py (is_global + CGNAT/IPv6 Block + 40 KB Stream)"]
    SSRF --> ENR
    OSSIE["Apache Ossie 0.1.1 YAML"] --> HASH["hmac.compare_digest sha256 Verification"]
    HASH --> BUNDLE["OKF v0.3 Bundle"]
    ENR --> BUNDLE
    BUNDLE --> SK1["Skill: okf-bundle-author (scripts/validate.py)"]
    BUNDLE --> SK2["Skill: okf-trust-consumer (scripts/scan.py)"]
```

## Authoring & Discovering Fresh Apache-2.0 Agent Skills (`06.1`)

Upstream `open-knowledge-format` publishes third-party skills named `skills/okf-generate/` and `skills/okf-consume/`. To maintain clean intellectual-property boundaries and prevent plugin namespace collisions when learners install both repositories, Workshop #14 authors two fresh Apache-2.0 teaching skills under Eri Santos's personal copyright:

| Skill Directory | Purpose | Bundled Reference & Script |
| :--- | :--- | :--- |
| **`skills/okf-bundle-author/`** | Teaches agents to create, repair, and migrate OKF v0.3 bundles cleanly (YAML 1.2, RFC 3339, file-relative links, `Attested Computation`, `v0.2`->`v0.3`) | `references/spec-rules.md` + thin `scripts/validate.py` delegating directly to `okf_lab.validator.main` |
| **`skills/okf-trust-consumer/`** | Teaches agents progressive disclosure, trust derivation (`team:` -> `machine-confirmed`), trivial-edit rule, staleness, 4-level conflict resolution, and fail-closed attestation | `references/trust-and-attestation.md` + thin `scripts/scan.py` delegating directly to `okf_lab.scanner.main` |

### Cross-Platform Installation & Discovery Conventions

Teams distribute OKF skills across coding agents using standard plugin managers (`agy plugin install https://github.com/open-knowledge-format/open-knowledge-format` for Antigravity CLI `1.3.2+`, Claude Code `/plugin marketplace add`, Codex CLI `codex plugin add`) or by copying a skill folder manually into `~/.agents/skills/` or `~/.gemini/config/skills/`.

How does an agent discover where an organization's OKF bundle lives?

1. **Explicit harness instructions:** `AGENTS.md` or `CLAUDE.md` pointing directly to `./knowledge/` or `data/bundles/acme_retail_v03/`.
2. **MCP server cards or tool configuration:** Declaring hosted Remote MCP endpoints or local MCP Toolbox paths.
3. **`llms.txt` `# Knowledge` sections:** Publishing links to public bundle roots.
4. **`.well-known/okf` (Non-Standardized Convention):** Explicitly documented in `okf.md/faq` as a *community convention some teams are adopting — **not** standardized in `SPEC.md`*. Discovery in OKF v0.3 remains intentionally explicit: you tell the agent where the knowledge lives rather than letting the agent guess.

## Engineering the `okf_enricher` ADK `2.15.0` Agent (`06.2`)

Upstream `src/reference_agent/` demonstrates a two-pass enrichment pipeline: a **BigQuery pass** (`BigQuerySource`) followed by an optional **web documentation pass**, concluding with `regenerate_indexes()`. Workshop #14 implements a hardened ADK `2.15.0` counterpart at `adk_agents/okf_enricher/` with four production guardrails:

1. **Sharded Table Family Collapsing (`_SHARD_SUFFIX_RE`):** Matches `^(?P<prefix>.+?)(?P<suffix>\d{6,8})$` so hundreds of daily GA4 tables (`events_20201101`..`events_20210131`) collapse into one `tables/events_.md` concept instead of flooding the bundle.
2. **Dry-Run Write Default:** `plan_enrichment_write(..., dry_run=True)` computes diffs and validates YAML 1.2 conformance before any bytes touch disk.
3. **Non-Shrinkage Guard:** Rejects any enrichment update that drops an existing `# Schema` section, deletes columns, or removes previously recorded `sources[]` entries.
4. **Zero Fabricated Trust:** Automated enrichers write `generated: { by: "okf-enricher/0.1.0", at: "<RFC3339>" }` and are strictly forbidden from writing or copying `verified[]` events — human or team verification must always come from an independent review step.
5. **Low-Cost Index Synthesis:** Calls `gemini-3.5-flash-lite` (`$0.10`/`$0.40` per 1M tokens) to synthesize concise one-sentence summaries for `index.md` directory listings.

## IP-Pinned SSRF-Hardened Web Ingestion (`06.3`, Control `F-02`)

Enrichment agents that crawl external documentation URLs face one of the most severe cloud vulnerabilities: **Server-Side Request Forgery (SSRF, `CWE-918`)** combined with **DNS rebinding (`CWE-367`)** and **memory exhaustion (`CWE-400`)**. Checking `urlparse(url).hostname` alone fails against:

- Cloud metadata endpoints (`169.254.169.254`), loopback (`127.0.0.1`, `::1`), and RFC-1918 private subnets (`10.0.0.0/8`).
- **Carrier-Grade NAT (`100.64.0.0/10`)** used internally by Kubernetes, Tailscale, and cloud VPC overlays (in some Python/OS interpretations, special care is required to reject `100.64.0.0/10` explicitly!).
- **IPv6-mapped IPv4 addresses** (`::ffff:169.254.169.254`), `6to4`, and `Teredo` tunnels that evade naive IPv4 subnet checks.
- **DNS rebinding (TOCTOU):** A malicious DNS server returns a public IP on validation (`socket.getaddrinfo`) and immediately flips to `169.254.169.254` on the HTTP client's second lookup.
- **HTTP `302` redirects** from an allowed public host to `http://169.254.169.254/computeMetadata/v1/`.
- **Multi-gigabyte response streams** that exhaust container memory if buffered via `response.text`.

`okf_lab/web_fetcher.py` defeats all six vectors deterministically:

```python
from okf_lab.web_fetcher import fetch_url_safe

page = fetch_url_safe(
    "https://docs.example.com/metrics/gross-margin",
    allowed_hosts=("docs.example.com",),
    allowed_path_prefixes=("/metrics/",),
    max_bytes=40_960,
    max_redirects=3,
)
print(page.resolved_ip, page.bytes_read, page.truncated)
```

1. **Scheme & Scope Check:** Permits `https://` strictly, matching `allowed_hosts`, `allowed_path_prefixes`, and `denied_path_substrings` (`SsrfBlockedError` otherwise).
2. **Global IP Validation (`validate_ip_is_global`):** Unwraps IPv6 `ipv4_mapped`, `sixtofour`, and `teredo` addresses, explicitly rejects `ipaddress.ip_network("100.64.0.0/10")` (CGNAT), and requires `ip.is_global` across **every** IP returned by DNS resolution.
3. **Connection-Level IP Pinning:** Connects directly to `https://{pinned_ip}:{port}{path}` (wrapping IPv6 in brackets) while sending `headers={"Host": orig_host}` and `extensions={"sni_hostname": orig_host}` (`httpx>=0.27.0`), closing the DNS rebinding window completely.
4. **Manual Redirect Validation & Bounded Streaming:** Sets `follow_redirects=False`, re-validating every redirect hop up to `MAX_REDIRECTS = 3` (`FetchLimitError` beyond 3 hops; `SsrfBlockedError` on unsafe target), enforces `connect=5.0s` / `read=10.0s` timeouts, and reads via `response.iter_bytes()` stopping strictly at `MAX_RESPONSE_BYTES = 40_960` (`40 KB`) without buffering oversized payloads (`truncated=True`, or `FetchLimitError` when `strict_size=True`).

## Pairing OKF v0.3 with Apache Ossie (`0.1.1`) Semantic Models (`06.3`)

OKF captures organizational prose, caveats, provenance, and trust tiers, while a semantic layer such as **Apache Ossie (incubating `0.1.1`)** defines structured datasets, metrics, dimensions, and joins. Pairing them lets agents query a **bounded menu of certified metrics and dimensions** instead of writing free-form SQL.

`data/ossie_model_sample/` demonstrates OKF's two additive pairing stages (`usecases/ossie/README.md`):

- **Stage 1 (Pinned Reference):** The OKF concept links to `acme_retail.ossie.yaml` using `semantic_model`, a cryptographic hash `semantic_model_version: "sha256:<hex>"`, and `#<kind>:<name>` link fragments (e.g., `#metric:gross_margin`).
- **Stage 2 (Bounded Query Surface):** Adds `metric`, `dimensions`, and `default_time_dimension` so the consuming agent submits structured semantic queries without touching raw table DDL.

To prevent timing side-channels and unverified model drift (`F-06`), `okf_lab.attestation.verify_ossie_model_hash()` computes the SHA-256 digest of the YAML file and validates it strictly using **`hmac.compare_digest()`**:

```python
from pathlib import Path
from okf_lab.attestation import verify_ossie_model_hash

ok, computed = verify_ossie_model_hash(
    Path("data/ossie_model_sample/acme_retail.ossie.yaml"),
    expected_hash="sha256:<expected_digest>",
)
```

## OKF Ecosystem Map, Data Agent Kit Bounds & Compact Handoffs (`06.4`)

The official OKF Ecosystem Map (`okf.md/ecosystem-map`) plots tools along **Maturity** (`0`–`10`) and **Ease of Use** (`0`–`10`), highlighting a clean architectural split:

- **Portable Layer (zero cloud dependencies):** `validate.py`, `okflint`, `OKF-Schema`, `perishables` (deterministic `--as-of` trust & attestation auditor), `okf-cli` (rierek), `okf-ingest` (DuckDB catalog), `W4G1/okf` (Rust CLI/TUI), `Knowledge Compiler`, `Prisment`, `LangChain OpenWiki`, `superops-team/okf`, and offline `viz.html`.
- **Enterprise Layer (IAM, search & fleet scale):** Google Cloud Knowledge Catalog (GA `okf-concept-v03` and Preview Context Sets), `metadataJobs`, `metadataFeeds`, `3` hosted Remote MCP endpoints, MCP Toolbox `v0.31.0+`, and **Data Agent Kit** (`curate-context` + `discover-assets`).

### Documented Capability Bounds of Data Agent Kit (`curate-context`)

Knowing what an upstream preview skill cannot do prevents wasted engineering sprints. Per official Knowledge Catalog documentation, `curate-context` **cannot**:
1. Certify catalog entries or modify IAM policies.
2. Create or edit Business Glossary terms.
3. Attach custom aspects directly onto source system entries such as `@bigquery`.
4. Author parameterized query templates, create `schema-join` `EntryLink`s, or author OSI/Ossie YAML files.

Those enterprise tasks belong to Terraform (`infra/main.tf`), GA `dataplex_v1` pipelines (`okf_lab/catalog_bridge.py`), or dedicated stewards.

### Compact Structured Handoffs in Multi-Agent Pipelines

When passing findings across multi-model pipelines (for example a larger planner routing to a fast synthesis model), replacing verbose multi-turn chat transcripts with a compact **OKF-structured handoff packet** (`concept_id`, `status`, `trust_tier`, `stale`, `attested_ok`, `receipt_id`, cited facts) eliminates redundant prompt context and reduces time-to-first-token (TTFT) while keeping every downstream claim traceable.

## Self-Check Review Questions

1. **Why does `web_fetcher.py` pass `extensions={"sni_hostname": orig_host}` when connecting to `https://{pinned_ip}`?**
   <details><summary>Answer</summary>When opening a TLS connection directly to a pinned IP address to prevent DNS rebinding, TLS servers require the original hostname in the ClientHello SNI extension (and the HTTP `Host` header) to present the matching certificate and route the virtual host.</details>
2. **Is `.well-known/okf` a normative requirement in `SPEC.md`?**
   <details><summary>Answer</summary>No. Per `okf.md/faq`, `.well-known/okf` is explicitly a non-standardized convention adopted by some teams. OKF v0.3 discovery is intentionally explicit via `AGENTS.md`, tool config, or MCP endpoints.</details>
3. **Why does `okf_enricher` refuse to write `verified[]` entries during BigQuery or web enrichment?**
   <details><summary>Answer</summary>An automated enrichment pass generates draft knowledge (`generated: { by, at }`). Writing `verified[]` simultaneously would collapse authorship and independent review, falsely inflating trust tiers.</details>

## Official References

- [OKF Ecosystem Map (`okf.md/ecosystem-map`)](https://okf.md/ecosystem-map)
- [OKF Skills & Installation (`okf.md/skill`)](https://okf.md/skill)
- [OKF FAQ (`okf.md/faq`)](https://okf.md/faq)
- [Apache Ossie Pairing Guide (`usecases/ossie/README.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/usecases/ossie/README.md)
- [Upstream Reference Agent (`src/reference_agent/sources/bigquery.py`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/bigquery.py)
- [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
