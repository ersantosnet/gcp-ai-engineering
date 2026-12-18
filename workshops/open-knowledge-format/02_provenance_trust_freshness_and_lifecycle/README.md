# Module 02 — Provenance, Trust, Freshness & Lifecycle

Module 02 implements the four core governance properties that distinguish an Open Knowledge Format (OKF) v0.3 corpus from plain documentation: **provenance** (`generated`, `sources[]`, objective credibility signals, and `[^id]` footnotes), **derived trust tiers** (`<scheme>:<id>` actors, verification recency `verified[].at >= generated.at`, and the trivial-edit rule), **freshness and lifecycle forwarding** (absolute RFC 3339 `stale_after`, `status`, and cycle-safe `superseded_by`), and **4-level conflict resolution paired with lossless OKF v0.2 to v0.3 migration**.

## Architecture Flow

```mermaid
flowchart TB
    DOC["Parsed OkfDocument (YAML 1.2 + RFC 3339)"] --> PROV["02.1 Provenance: generated + sources + usage_window + Footnotes"]
    DOC --> TRUST["02.2 Trust: Actor Schemes + verified.at >= generated.at (I204) + Trivial-Edit Rule"]
    DOC --> FRESH["02.3 Freshness & Lifecycle: stale_after (I205) + status + Cycle-Safe superseded_by"]
    PROV & TRUST & FRESH --> RANK["02.4 Conflict Resolver: status -> trust_tier -> freshness -> newest generated.at"]
    V02["OKF v0.2 Legacy Bundles & Context Sets"] <-->|"okf_lab.migration (Read-Only catalog.yaml)"| DOC
```

## Module Lessons

Every lesson ships an intuition-first `README.md`, a five-badge portable `demo.ipynb`, offline `--dry-run` `demo.py` and `solution.py` scripts, and a learner starter `exercise.py`.

| Lesson | Topic | Core `okf_lab` APIs & Spec Rules | Learning Bridge |
| :--- | :--- | :--- | :--- |
| [02.1 — Provenance, Credibility Signals & Footnotes](./02.1_provenance_credibility_signals_and_footnotes/README.md) | `generated` vs. `sources[]` (`E210`, `E213`), objective credibility signals (`author`, `usage_count` + `usage_window`, `last_modified`), Markdown `[^id]` footnotes | `parse_okf_file`, `validate_bundle`, `parse_rfc3339`, `scan_bundle` | [06 · From EDA to Data Contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) |
| [02.2 — Actor Schemes & Trust Tier Derivation](./02.2_actor_schemes_and_trust_tier_derivation/README.md) | `<scheme>:<id>` actors (`human:`, `team:`, `process:`, `<producer>/<version>`), why `team:` yields `machine-confirmed`, trivial-edit rule, `I204` historical verification | `classify_actor`, `partition_verifications`, `derive_trust_tier`, `should_bump_generated_at` | [03 · Probability and Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) |
| [02.3 — Freshness, Staleness & Lifecycle Forwarding](./02.3_freshness_staleness_and_lifecycle_forwarding/README.md) | Absolute RFC 3339 `stale_after` (malformed fails non-fresh, `I205`), `status` (`stable`/`draft`/`deprecated`/unknown), cycle-safe `superseded_by`, non-standard keys (`W150`) | `is_stale`, `effective_status`, `resolve_superseded_chain`, `SupersededCycleError`, `validate_bundle` | [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md) |
| [02.4 — Conflict Resolution & v0.2 to v0.3 Migration](./02.4_conflict_resolution_and_v02_to_v03_migration/README.md) | 4-level conflict precedence, lossless `v0.2` to `v0.3` migration across `legacy_v02_bundle/` and `acme_retail_v02_context_set/` (cross-linked to Workshop #13 Lesson `02.4`) | `resolve_conflict`, `detect_bundle_layout`, `migrate_v02_to_v03`, `export_v03_to_v02_context_set` | [04 · Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) |

## Quick Verification Commands

Run all Module 02 scripts completely offline from `workshops/open-knowledge-format/`:

```bash
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.1_provenance_credibility_signals_and_footnotes/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.2_actor_schemes_and_trust_tier_derivation/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.3_freshness_staleness_and_lifecycle_forwarding/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.4_conflict_resolution_and_v02_to_v03_migration/demo.py --dry-run
```

## Companion Reference Hubs

- **Workshop Hub:** [Open Knowledge Format (OKF) v0.3 Workshop Overview](../README.md)
- **Previous Module:** [Module 01 — Foundations & Spec Anatomy](../01_foundations_and_spec_anatomy/README.md)
- **Textbook Lecture:** [Lecture 02 — Provenance, Trust, Freshness & Lifecycle](../lectures/02_provenance_trust_freshness_and_lifecycle.md)
- **Architecture Decision Record:** [ADR-02 — Trust, Freshness & v0.2 Migration](../architectures/02_adr_trust_freshness_and_v02_migration.md)
- **Operator Cheatsheet:** [Cheatsheet 02 — Trust, Freshness & Conflict Resolution](../cheatsheets/02_trust_freshness_and_conflict_resolution.md)
- **Next Module Preview:** [Lecture 03 — Validation, Scanning & Reference Bundles](../lectures/03_validation_scanning_and_reference_bundles.md)

## Official OKF v0.3 & Knowledge Catalog Documentation

| Guide | Purpose |
| :--- | :--- |
| [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) | Normative rules for provenance, trust, freshness, lifecycle, and conflict resolution |
| [Upstream Trust Reference (`trust.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md) | Consumer guidance on actor schemes, recency, and conflict precedence |
| [Upstream Migration Reference (`migration.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/migration.md) | Official breaking-change checklist from OKF v0.2 to v0.3 |
| [Google Cloud Knowledge Catalog Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) | Preview Context Set structure (`OKF v0.2`) bridged in Lesson `02.4` |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
