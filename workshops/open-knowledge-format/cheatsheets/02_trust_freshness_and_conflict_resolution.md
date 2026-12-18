# Cheatsheet 02 — Trust Tiers, Freshness, Conflict Precedence & v0.2 Migration

## Actor Schemes & Derived Trust Tiers (`okf_lab/trust.py`)

A verification event in `verified[]` is **current** if and only if `generated.at` is absent OR `parse_rfc3339(verified[].at) >= parse_rfc3339(generated.at)`. Events older than `generated.at` remain in the file as audit history and emit informational code **`I204`**.

| Actor Pattern | `classify_actor()` | Derived Trust Tier (When Current) | Key Rule |
| :--- | :---: | :---: | :--- |
| `human:<id>` | `human` | **`human-reviewed`** | Sole actor scheme that grants `human-reviewed` |
| `team:<id>` | `team` | **`machine-confirmed`** | Group sign-offs never assert individual human review |
| `process:<id>` | `process` | **`machine-confirmed`** | Automated pipelines, CI jobs, DQ runners |
| `<producer>/<version>` | `producer` | **`machine-confirmed`** | Agents and enrichment tools (e.g., `okf-enricher/0.1.0`) |
| No current events | — | **`unverified`** | Includes concepts whose only verifications are historical (`I204`) |

- **Trivial-Edit Rule (`should_bump_generated_at`):** Formatting, whitespace, typo, and link-path rewrites **do not** bump `generated.at` (preserving current verifications). Substantive edits to claims, formulas, or schema semantics **must** bump `generated.at`, intentionally downgrading older verifications to historical (`I204`).

## Freshness, Lifecycle & Non-Standard Keys

| Property | Canonical v0.3 Behavior | Common Pitfall / Undefined Key Contrast |
| :--- | :--- | :--- |
| **Freshness (`stale_after`)** | Stale when `now >= parse_rfc3339(stale_after)` (`I205`). Malformed value fails **non-fresh** (`stale=True`). | `ttl` and `review_by` are not defined in OKF v0.3 (not forbidden per `SPEC.md` §4.1, but ignored by freshness checks; emits `W150` hint). |
| **Status (`status`)** | `draft`, `stable` (default if omitted), `deprecated`. Any other string maps to `unknown` (treated as non-current). | `active`, `superseded`, `archived` are not standard `status` values and map to `unknown`. |
| **Forwarding (`superseded_by`)** | Followed iteratively when `status: deprecated` with cycle detection (`max_hops = 16` -> `SupersededCycleError`) and containment check (`PathSecurityError`). | `replaced_by` is undefined; `superseded_by` on a non-deprecated concept emits warning `W140`. |
| **Verification time** | Always `verified[].at` (RFC 3339). | Top-level `verified_at` is undefined in OKF v0.3. |

## Four-Level Conflict Precedence (`resolve_conflict`)

When multiple concepts answer the same question, rank candidates strictly in this order:

1. **Lifecycle `status`:** `stable` (3) `>` `draft` (2) `>` `deprecated` (1) `>` `unknown` (0).
2. **Derived `trust_tier`:** `human-reviewed` (3) `>` `machine-confirmed` (2) `>` `unverified` (1).
3. **Freshness:** `non-stale` (`stale=False`) `>` `stale` (`stale=True`).
4. **Recency:** Newest `generated.at` descending.

## Lossless OKF v0.2 ↔ v0.3 Migration Matrix (`okf_lab/migration.py`)

Supports both generic `legacy_v02_bundle/` and Knowledge Catalog Preview `acme_retail_v02_context_set/` without mutating source directories or editing tool-managed `catalog.yaml`.

| OKF v0.2 Construct | OKF v0.3 Upgraded Construct | Inverse v0.3 → v0.2 Context Set Projection |
| :--- | :--- | :--- |
| `okf_version: "0.2"` | `okf_version: "0.3"` + `x-okf-migrated-from: "0.2"` | Restores v0.2 Context Set layout (`agents.md`, `assets/`, `documents/concepts/`) |
| `provenance` block | `generated: { by, at }` + `sources[]` | Preserves `generated`/`sources` in v0.2 frontmatter |
| `verified: true` + `attestation` | `verified: [{ by: "team:<attestation>", at: <date> }]` | Retains verification metadata; reports `I204` recency downgrades |
| Bundle-root relative path (`tables/orders.md`) | File-relative path (`../tables/orders.md` from `metrics/`) | Re-projects edges into `_links.yaml` + `x-kc-links` |
| Tool-managed `catalog.yaml` | Read strictly read-only; metadata preserved in `x-kc-*` | Never forges mutable `catalog.yaml` on disk without dry-run preview |
| Subdirectory `index.md` | Kept strictly frontmatter-free | `agents.md` acts as Context Set entry index |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
