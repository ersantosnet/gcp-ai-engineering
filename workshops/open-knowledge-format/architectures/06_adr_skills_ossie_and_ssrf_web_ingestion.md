# ADR-06 — Fresh Apache-2.0 Skills, Ossie Pairing & IP-Pinned Web Ingestion

**Status:** Accepted · **Module:** [`06_skills_reference_agent_and_ecosystems`](../06_skills_reference_agent_and_ecosystems/README.md) · **Security Control:** `F-02`

## Context

Teaching agents to author and consume OKF v0.3 bundles requires reusable Agent Skills (`SKILL.md` + deterministic scripts), a safe enrichment loop for BigQuery metadata and external documentation pages, and interoperability with semantic layers such as **Apache Ossie (`0.1.1`)**. Copying upstream third-party skill names (`okf-generate`, `okf-consume`) risks namespace collisions and copyright confusion, while naive `httpx.get()` web ingestion exposes cloud workloads to Server-Side Request Forgery (SSRF), DNS rebinding, CGNAT/IPv6 bypasses, and unbounded memory exhaustion.

## Decision

1. **Collision-Free Fresh Apache-2.0 Skills (`skills/`):**
   - Author two clean Apache-2.0 teaching skills under Eri Santos's personal copyright:
     - `skills/okf-bundle-author/` (with `references/spec-rules.md` and thin `scripts/validate.py` delegating to `okf_lab.validator.main`).
     - `skills/okf-trust-consumer/` (with `references/trust-and-attestation.md` and thin `scripts/scan.py` delegating to `okf_lab.scanner.main`).
   - Document discovery options accurately (`AGENTS.md`, `llms.txt`, MCP server cards, and `.well-known/okf` explicitly labeled as a **non-standardized community convention** per `okf.md/faq`, not a normative `SPEC.md` requirement).
2. **IP-Pinned, Streaming SSRF-Hardened Web Fetcher (`okf_lab/web_fetcher.py`):**
   - Require `https://` scheme exclusively and enforce host/path allowlists and deny substrings before any network call.
   - Resolve DNS via `resolve_and_pin_host()` and verify **every** returned address with `validate_ip_is_global()`: reject loopback, private, link-local (`169.254.169.254`), multicast, reserved, unspecified, **CGNAT `100.64.0.0/10`**, and unwrapped IPv6 `ipv4_mapped` (`::ffff:169.254.169.254`), `sixtofour`, and `teredo` addresses (raising `SsrfBlockedError`).
   - Eliminate DNS rebinding (TOCTOU) by connecting directly to `https://{pinned_ip}:{port}{path}` with `headers={"Host": orig_host}` and `extensions={"sni_hostname": orig_host}` (`httpx>=0.27.0`).
   - Disable automatic redirects (`follow_redirects=False`), re-validating every redirect hop up to `MAX_REDIRECTS = 3` (raising `FetchLimitError` beyond 3 hops or `SsrfBlockedError` on unsafe targets).
   - Enforce `CONNECT_TIMEOUT_S = 5.0`, `READ_TIMEOUT_S = 10.0`, and streaming `response.iter_bytes()` capped at `MAX_RESPONSE_BYTES = 40_960` (`40 KB`) without buffering oversized responses (`truncated=True` by default, or `FetchLimitError` when `strict_size=True`).
3. **Apache Ossie `0.1.1` Two-Stage Semantic Pairing & Constant-Time Hash Check:**
   - Model Stage 1 (`semantic_model`, `semantic_model_version: "sha256:..."`, `#<kind>:<name>` fragments) and Stage 2 (`metric`, `dimensions`, `default_time_dimension`) in `data/ossie_model_sample/`.
   - Verify semantic model file integrity exclusively via `okf_lab.attestation.verify_ossie_model_hash()` using `hmac.compare_digest` (constant-time digest comparison).
4. **Enrichment Guardrails (`adk_agents/okf_enricher/`):**
   - Default all bundle writes to `dry_run=True`, enforce non-shrinkage guards rejecting removal of `# Schema` sections or existing `sources`, forbid fabricating `verified[]` entries during automated enrichment, and use `gemini-3.5-flash-lite` for one-sentence `index.md` summaries.

## Consequences

- **Positive:** Blocks cloud metadata SSRF (`169.254.169.254`), DNS rebinding, CGNAT/IPv6 bypasses, and OOM payload floods; preserves clean Apache-2.0 provenance for skills; pairs narrative OKF governance with bounded semantic queries.
- **Trade-off:** Connection-level IP pinning requires explicit `Host` header and `sni_hostname` extension management, which is encapsulated inside `web_fetcher.py` and verified via `FakeDnsResolver` + `FakeHttpxTransport`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
