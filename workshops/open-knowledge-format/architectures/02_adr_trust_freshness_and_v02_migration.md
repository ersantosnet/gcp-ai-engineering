# ADR-02 — Trust Tiers, Freshness & Lossless OKF v0.2↔v0.3 Migration

**Status:** Accepted · **Module:** [`02_provenance_trust_freshness_and_lifecycle`](../02_provenance_trust_freshness_and_lifecycle/README.md) · **Security Control:** `F-03`

## Context

OKF v0.3 (released November 18, 2026) introduced two breaking changes over v0.2: file-relative path resolution and strict recency filtering for `verified[]` events (`verified[].at >= generated.at`). Simultaneously, Google Cloud Knowledge Catalog Context Sets (Preview, November 24, 2026) currently operate on OKF v0.2 layouts (`catalog.yaml`, `_links.yaml`, `bundle/`). Consumers must derive deterministic trust, freshness, and conflict rankings without fabricating human authority or hanging on cyclic `superseded_by` chains, while teams need a lossless bridge between v0.2 and v0.3 bundles.

## Decision

1. **Strict Actor Scheme Classification & Trust Derivation (`okf_lab/trust.py`):**
   - Validate actor identifiers against `<scheme>:<id>` (`human:`, `team:`, `process:`) or `<producer>/<version>`.
   - Partition `verified[]` into **current** (`verified[].at >= generated.at`, or `generated` absent) and **historical** (`verified[].at < generated.at`, emitting informational code `I204`).
   - Derive `trust_tier` strictly from **current** verifications: `human-reviewed` requires at least one current `human:` actor; `team:`, `process:`, and `<producer>/<version>` yield `machine-confirmed`; zero current events yield `unverified`.
   - Implement the **trivial-edit rule** (`should_bump_generated_at`): whitespace, formatting, and link-only rewrites do not bump `generated.at` (preserving current verifications), whereas semantic claim, schema, or formula edits bump `generated.at` and intentionally downgrade older verifications to historical (`I204`).
2. **Fail-Non-Fresh Staleness & Cycle-Safe Lifecycle Forwarding:**
   - Evaluate `stale_after` strictly as `now >= parse_rfc3339(stale_after)`. Malformed `stale_after` values fail non-fresh (`stale=True`).
   - Default absent `status` to `stable`; treat any unknown status string (`active`, `archived`, `superseded`) as `unknown` (non-current) without rejecting the bundle.
   - Resolve `superseded_by` chains iteratively with a visited set and `max_hops = 16`, raising `SupersededCycleError` on cycles or excessive hop depth and `PathSecurityError` on escaping paths.
   - Enforce the 4-level OKF conflict precedence: `(1) status` (`stable > draft > deprecated > unknown`), `(2) trust_tier` (`human-reviewed > machine-confirmed > unverified`), `(3) freshness` (`non-stale > stale`), `(4) newest generated.at`.
3. **Lossless `v0.2`↔`v0.3` Migrator (`okf_lab/migration.py`):**
   - Detect and migrate both generic `legacy_v02_bundle/` and Knowledge Catalog `acme_retail_v02_context_set/` layouts without ever mutating source files or hand-editing tool-managed `catalog.yaml`.
   - Map v0.2 `provenance` to `generated` + `sources`, convert boolean `verified: true` + `attestation` to `verified: [{ by: "team:<attestation>", at: <date> }]`, rewrite bundle-root paths to file-relative paths, preserve all unknown keys and `x-okf-migrated-from: "0.2"` / `x-kc-*` metadata, and support inverse projection back to OKF v0.2 Context Set layout (`agents.md`, `assets/`, `documents/concepts/`, `_links.yaml`).

## Consequences

- **Positive:** Prevents stale approvals from masquerading as current reviews, stops team-level sign-offs from claiming individual human accountability, eliminates infinite loops on cyclic deprecations, and bridges upstream OKF v0.3 with Preview Knowledge Catalog v0.2 seamlessly.
- **Trade-off:** Legacy v0.2 bundles with `verified: true` downgrade cleanly to `machine-confirmed` (`team:`) or historical (`I204`) until re-verified by an explicit `human:` actor after migration.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
