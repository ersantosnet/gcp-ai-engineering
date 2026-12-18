# Lecture 02 — Provenance, Trust Tiers, Freshness, Lifecycle & v0.2 Migration

**Module:** [02 — Provenance, Trust, Freshness & Lifecycle](../02_provenance_trust_freshness_and_lifecycle/README.md) · **Companion Labs:** `02.1`–`02.4` · **ADR:** [ADR-02](../architectures/02_adr_trust_freshness_and_v02_migration.md) · **Cheatsheet:** [02 — Trust, Freshness & Conflict Resolution](../cheatsheets/02_trust_freshness_and_conflict_resolution.md) · **Estimated Study Time:** 60 minutes

Plain Markdown alone cannot tell an AI agent whether a KPI definition was authored five minutes ago by an exploratory LLM or signed off last week by the VP of Finance — or whether a subsequent edit quietly invalidated that sign-off. OKF v0.3 elevates **provenance, trust, freshness, lifecycle, and attestation** to first-class frontmatter properties. This chapter develops the exact semantics of the first four properties (leaving runtime attestation to [Lecture 04](04_attested_computations_and_runtime_verification.md)) and builds the lossless **OKF v0.2 ↔ v0.3 migrator** bridging upstream v0.3 with Google Cloud Knowledge Catalog's Preview v0.2 Context Sets.

## Learning Objectives

After studying this chapter and completing Lessons `02.1` through `02.4`, you will be able to:

1. Model claim-level provenance with `sources[]`, objective credibility signals (`author`, `usage_count` + sibling `usage_window`, `last_modified`), and CommonMark `[^id]` footnotes.
2. Derive deterministic trust tiers (`human-reviewed`, `machine-confirmed`, `unverified`) from `<scheme>:<id>` actors, enforcing the `team:` -> `machine-confirmed` rule, verification recency (`verified[].at >= generated.at`, `I204`), and the trivial-edit rule.
3. Evaluate absolute RFC 3339 `stale_after` freshness checks, lifecycle `status` values (`draft`, `stable`, `deprecated`, unknown -> non-current), and cycle-safe `superseded_by` forwarding chains.
4. Rank competing concepts using OKF's 4-level conflict precedence and execute lossless bidirectional migrations between OKF v0.2 (`legacy_v02_bundle/` and `acme_retail_v02_context_set/`) and OKF v0.3.

## First-Principles Mental Model

Consider two teams maintaining documentation for **Gross Margin**. A legacy wiki note says `Revenue - Product Cost`, was reviewed by a human two years ago, and was never deleted. A new finance standard says `Revenue - (Product + Fulfillment + Shipping + Payment Fees)`, was updated yesterday, and was confirmed by `human:analytics-lead`. Without machine-readable trust, freshness, and lifecycle metadata, a vector search retriever sees both paragraphs as equally authoritative text.

```mermaid
flowchart TB
    DOC["Parsed OkfDocument Frontmatter"] --> P1["1. Lifecycle Status (stable > draft > deprecated > unknown)"]
    P1 -->|"status == deprecated and superseded_by"| FWD["Cycle-Safe Forwarding (max_hops = 16)"]
    DOC --> P2["2. Verification Recency Filter (verified.at >= generated.at)"]
    P2 -->|"Older than generated.at"| HIST["Historical Verification (Info I204)"]
    P2 -->|"Current Events Only"| TIER["Derive Trust Tier: human: -> human-reviewed, team:/process:/producer -> machine-confirmed, none -> unverified"]
    DOC --> P3["3. Freshness Gate (now >= stale_after or malformed -> stale I205)"]
    P1 & TIER & P3 --> RANK["4-Level Conflict Resolver: status -> trust_tier -> freshness -> newest generated.at"]
```

Notice a core design principle: **trust, freshness, and lifecycle are orthogonal axes**. A `human-reviewed` document can still be **stale** (`now >= stale_after`), meaning *"check again before relying blindly"*, not *"this fact is false"*. Likewise, a `deprecated` document can remain `human-reviewed` for historical auditability while forwarding active callers via `superseded_by`.

## Property 1: Provenance, Credibility Signals & Footnotes (`02.1`)

OKF v0.3 refuses to store opaque subjective credibility scores (such as `confidence: 0.92` invented by an LLM). Instead, `sources[]` records **objective, auditable signals** so downstream consumers can apply their own policies:

```yaml
usage_window:
  from: "2026-09-01"
  to: "2026-11-30"
sources:
  - id: finance-handbook
    resource: https://internal-docs.example.com/finance/margin-standard
    title: Acme Retail Q4 Margin Accounting Standard
    author: team:corporate-finance
    usage_count: 1420
    last_modified: "2026-11-10T16:00:00Z"
```

- **Required field per entry:** Only `resource` is required inside each `sources[]` item (`E213` if missing).
- **Credibility signals:** `author` establishes authority; `usage_count` paired with the top-level sibling `usage_window: { from, to }` measures real-world liveness and adoption order of magnitude; `last_modified` exposes upstream drift.
- **Claim-level footnotes:** Body sentences link directly to `sources[].id` using standard GFM footnotes (`Gross margin deducts all four COGS components[^finance-handbook].`), keeping prose readable while making every factual claim traceable.

## Property 2: Actor Schemes, Trust Tiers & the Trivial-Edit Rule (`02.2`)

OKF distinguishes **who authored or last modified** a document (`generated: { by, at }`) from **who independently confirmed** its accuracy (`verified: [{ by, at }]`).

### Actor Scheme Classification (`okf_lab/trust.py`)

Every `by` value conforms to `ACTOR_SCHEME_RE`:

| Actor Scheme | Example | `classify_actor()` | Trust Tier When Current | Rationale |
| :--- | :--- | :---: | :---: | :--- |
| `human:<id>` | `human:analytics-lead` | `human` | **`human-reviewed`** | Named individual accountable for verifying the concept |
| `team:<id>` | `team:finance-ops` | `team` | **`machine-confirmed`** | Group labels are organizational umbrellas, not an auditable individual human sign-off |
| `process:<id>` | `process:ci-schema-check` | `process` | **`machine-confirmed`** | Deterministic automated pipeline or CI check |
| `<producer>/<version>` | `okf-enricher/0.1.0` | `producer` | **`machine-confirmed`** | Automated enrichment agent or producer binary |
| Unrecognized format | `alice` (no scheme) | `invalid` | Does not elevate tier | Missing scheme breaks unambiguous actor attribution |

> [!IMPORTANT]
> **Why `team:` Yields `machine-confirmed`, Never `human-reviewed`:** OKF v0.3 deliberately added the `team:` actor scheme while restricting `human-reviewed` strictly to `human:` actors. When `policies/margin-standard.md` carries `verified: [{ by: "team:finance-ops", at: "2026-11-20" }]`, `derive_trust_tier()` returns `"machine-confirmed"`. Treating a team alias as `human-reviewed` would hide individual accountability during audits.

### Current vs. Historical Verifications (`I204`) — v0.3 Breaking Change

In OKF v0.2, any `verified` entry counted indefinitely, even if an agent rewrote the body afterward. OKF v0.3 fixes that vulnerability with a strict recency rule implemented in `partition_verifications()`:

- A verification event is **current** iff `generated.at` is absent **or** `parse_rfc3339(v["at"]) >= parse_rfc3339(generated["at"])`.
- Any verification event with `v["at"] < generated["at"]` is **historical**: it stays in the YAML file as permanent audit history, triggers informational diagnostic **`I204`**, and is **excluded** from `derive_trust_tier()`.

### The Trivial-Edit Rule (`should_bump_generated_at`)

Because bumping `generated.at` immediately demotes prior verifications to historical (`I204`), careless tooling would invalidate human sign-offs on every linter pass. `okf_lab/trust.py` implements the **trivial-edit rule**:

- **Do NOT bump `generated.at`:** Whitespace adjustments, Markdown table alignment, typo fixes, link-path rewrites (such as migrating `tables/orders.md` to `../tables/orders.md`), or adding non-semantic formatting.
- **MUST bump `generated.at`:** Changing a KPI formula, adding or dropping a SQL join, modifying a policy rule, altering schema columns, or updating `sources[]` claims.

## Property 3 & Property 4: Freshness, Lifecycle & Non-Standard Keys (`02.3`)

### Deterministic Freshness (`stale_after`)

OKF uses an **absolute RFC 3339 instant** (`stale_after: "2027-06-30"`) rather than a relative TTL (`ttl: 90d`) because relative intervals drift whenever a file is copied or touched without git history. `is_stale()` compares `now >= parse_rfc3339(stale_after)`:

- When `stale_after` is absent -> `(False, "no stale_after")`.
- When `now < stale_after` -> `(False, "fresh")`.
- When `now >= stale_after` -> `(True, "stale_after elapsed")` (validator emits **`I205`**).
- When `stale_after` is malformed -> **fails non-fresh** (`True`, `"malformed stale_after"`), guaranteeing broken dates never pass silently as fresh.

### Lifecycle (`status`) & Cycle-Safe `superseded_by`

`effective_status()` maps `status` cleanly:

- Omitted `status` defaults to **`stable`**.
- `draft`, `stable`, and `deprecated` evaluate directly.
- Any other value (such as `active`, `archived`, or `superseded`) evaluates to **`unknown`** and is treated as **non-current** — consumers never reject a bundle over an unfamiliar status string, nor do they mistake `archived` for `stable`.

When `status: deprecated` and `superseded_by` is present, `resolve_superseded_chain()` normalizes each hop (supporting leading-`/` bundle-root paths, file-relative paths like `gross-margin.md` or `../metrics/gross-margin.md`, and bare concept IDs), rejects `..` escapes or dot-segments with `PathSecurityError`, tracks visited concept IDs, and enforces `max_hops = 16`. Any cycle (`A -> B -> A`) or hop overflow raises **`SupersededCycleError`** containing the traversed path. Setting `superseded_by` on a non-deprecated concept emits warning **`W140`**.

### Contrasting Undefined Keys (`SPEC.md` §4.1)

A subtle distinction in OKF v0.3 trips up naive validators: keys such as `verified_at`, `ttl`, `review_by`, and `replaced_by` are **undefined** in OKF v0.3, **not forbidden**. `SPEC.md` §4.1 allows producers to add custom keys at any level (recommending the `x-<producer>-<name>` prefix to prevent future collisions) and forbids consumers from rejecting unknown keys. `okf_lab/validator.py` therefore emits advisory warning **`W150`** on common non-standard lifecycle/freshness typos without failing default conformance.

## Four-Level Conflict Resolution & Lossless v0.2 ↔ v0.3 Migration (`02.4`)

### Deterministic Conflict Precedence (`resolve_conflict`)

When a bundle or federated search returns multiple candidate concepts answering the same user question, `resolve_conflict(docs, as_of=...)` ranks candidates strictly by four descending keys:

1. **`status` rank:** `stable` (`3`) `>` `draft` (`2`) `>` `deprecated` (`1`) `>` `unknown` (`0`).
2. **`trust_tier` rank:** `human-reviewed` (`3`) `>` `machine-confirmed` (`2`) `>` `unverified` (`1`).
3. **Freshness:** `not stale` (`1`) `>` `stale` (`0`).
4. **Authorship recency:** newest `generated.at` timestamp descending.

In `data/bundles/acme_retail_v03/`, `metrics/gross-margin.md` (`stable`, `human-reviewed`, fresh) cleanly outranks `metrics/gross-margin-legacy.md` (`deprecated`, historical `I204` -> `unverified`, stale `2025-01-01`). Similarly, `policies/margin-standard.md` (`stable`, `team:finance-ops` -> `machine-confirmed`) outranks `policies/revenue-recognition.md` (`draft`, `unverified`).

### Bridging OKF v0.2 and OKF v0.3 (`okf_lab/migration.py`)

While upstream `open-knowledge-format` standardized on **v0.3** on November 18, 2026, Google Cloud Knowledge Catalog's Preview Context Sets (`curate-context` and `@google-cloud/kcmd`, covered in [Workshop #13 Lesson 02.4](../../knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md)) currently target **v0.2**. Teams operating across both layers need a deterministic, lossless bridge.

`okf_lab/migration.py` detects and migrates **both** v0.2 variants without mutating source files:

1. **Generic OKF v0.2 (`data/bundles/legacy_v02_bundle/`):** `okf_version: "0.2"`, v0.2 `provenance` block, boolean `verified: true`, bundle-root relative paths stored in metadata (`tables/orders.md`), and custom extension keys (`x-legacy-owner`).
2. **Knowledge Catalog OKF v0.2 Context Set (`data/bundles/acme_retail_v02_context_set/`):** Tool-managed read-only `catalog.yaml` (`type: context-set`, `id: okf-retail-context-set`), `_links.yaml` edge manifest, `agents.md`, `assets/orders.md`, `documents/concepts/gross-margin.md`, and `learnings/cogs_left_join_trap.md`.

```python
from pathlib import Path
from okf_lab.migration import detect_bundle_layout, migrate_v02_to_v03, export_v03_to_v02_context_set

src = Path("data/bundles/acme_retail_v02_context_set")
assert detect_bundle_layout(src) == "context_set_v02"

report = migrate_v02_to_v03(src, Path("/tmp/out_v03"), dry_run=True)
print(report.files_processed, report.links_rewritten, report.trust_downgrades)
```

Key migration invariants:

- `catalog.yaml` is opened strictly **read-only**; `migrate_v02_to_v03()` preserves its identifiers in `x-kc-*` extensions and never hand-edits tool-managed manifests.
- v0.2 `provenance` maps cleanly to `generated: { by, at }` plus `sources[]`, stamped with `x-okf-migrated-from: "0.2"`.
- Boolean `verified: true` + `attestation` upgrades to `verified: [{ by: "team:<attestation>", at: <date> }]`, transparently reporting any resulting recency downgrade (`I204`) in `MigrationReport.trust_downgrades`.
- Bundle-root paths rewrite to file-relative paths (`tables/orders.md` -> `../tables/orders.md` from `metrics/`), and `_links.yaml` edges project into file-relative cross-links plus `x-kc-links` for lossless inverse export via `export_v03_to_v02_context_set()`.

## Self-Check Review Questions

1. **A concept was verified by `human:finance-vp` on `2026-10-01`. On `2026-11-15`, an agent adds a new COGS join and bumps `generated.at` to `2026-11-15T12:00:00Z`. What is the derived trust tier and what diagnostic code is emitted?**
   <details><summary>Answer</summary>Because `2026-10-01 < 2026-11-15T12:00:00Z`, the prior verification becomes historical (emitting `I204`), leaving zero current verification events. `derive_trust_tier()` therefore returns `"unverified"` until a current verification event with `at >= 2026-11-15T12:00:00Z` is added.</details>
2. **Why does `is_stale()` treat a malformed `stale_after: "next-quarter"` value as stale instead of ignoring it?**
   <details><summary>Answer</summary>Failing non-fresh prevents broken or typoed expiration dates from granting infinite freshness to potentially outdated operational or financial rules.</details>
3. **Why does `migrate_v02_to_v03()` map v0.2 `verified: true` + `attestation: "finance-ops"` to `team:finance-ops` instead of `human:finance-ops`?**
   <details><summary>Answer</summary>Fabricating a `human:` actor from a legacy boolean flag would overstate trust without identifying an accountable individual. Mapping to `team:` preserves the provenance cleanly at the `machine-confirmed` tier until an individual human re-verifies in v0.3.</details>

## Official References

- [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md)
- [Upstream Migration Reference (`skills/okf-generate/references/migration.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/migration.md)
- [Upstream Trust Reference (`skills/okf-consume/references/trust.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md)
- [Google Cloud Knowledge Catalog Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
