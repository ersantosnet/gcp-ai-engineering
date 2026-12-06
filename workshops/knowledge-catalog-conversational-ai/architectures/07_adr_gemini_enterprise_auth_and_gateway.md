# ADR-07 — Gemini Enterprise Auth Boundaries, Agent Gateway & `CheckGrounding`

**Status:** Accepted · **Module:** `07_gemini_enterprise_federated_search_and_a2a`

## Context

Enterprise rollouts of Gemini Enterprise routinely conflate connector authentication protocols (`OAuth 2.1` vs `OAuth 2.0`), mistake the Knowledge Catalog Assistant toggle for a standalone data store, miss the shared-SA behavior of the API-only AlloyDB connector, or expose direct A2A endpoints that bypass Agent Gateway policies.

## Decision

1. **Assistant-Level Toggle & Org Policy:** Treat `Enable Knowledge Catalog` as an app-level Assistant toggle (Preview), never a separate data store, and constrain permitted sources with `constraints/discoveryengine.managed.allowedDataSources` (`bigquery_mcp`, `spanner`, `cloudsql`, `alloydb`, `custom_mcp`).
2. **Explicit Auth & AlloyDB Distinction:** Document **IAM / `OAuth 2.1`** for 1P Data Cloud MCP connectors versus **`OAuth 2.0`** for 3P connectors and A2A `Authorization` headers (paired with `X-Serverless-Authorization` OIDC on Cloud Run). Flag the **dual-AlloyDB caveat**: console 1P federated connector preserves per-user IAM trimming, whereas the API-only `v1alpha` connector executes under shared **`AUTH_MODE_SERVICE_ACCOUNT`**.
3. **Regional Alignment & Gateway Enforcement:** Validate app-to-gateway region pairing (`global -> us-central1`, `eu -> europe-west1`) via `validate_regional_alignment()`. Route production A2A (`v0.3`, published via `agents-cli publish gemini --gemini-app-id` on `agents-cli >= 1.15.0`) and MCP traffic through **Agent Registry + Agent Gateway** because direct-A2A bypasses gateway policies.
4. **Claim-Level Grounding:** Verify synthesized narratives with strictly keyword-only `CheckGroundingClient(*, citation_threshold=0.6, enable_claim_level_score=True, limits=GroundingLimits(max_facts=200))` respecting the `4,096`-token cap, and cross-link declarative A2UI (`v0.8`/`v0.9`) to `google-adk-advanced`.

## Consequences

- **Positive:** Prevents silent privilege escalation on shared-SA AlloyDB paths and catches ungrounded prose claims before executive display.
- **Trade-off:** `CheckGrounding` adds one RPC hop per synthesized answer and requires chunking fact sets above `200` chunks or `4,096` tokens.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
