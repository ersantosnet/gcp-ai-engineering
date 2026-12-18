---
name: okf-bundle-author
description: Author, structure, migrate, and validate Open Knowledge Format (OKF) v0.3 bundles using YAML 1.2 frontmatter, RFC 3339 timestamps, file-relative links, and Attested Computation contracts.
---

# OKF v0.3 Bundle Authoring Skill (`okf-bundle-author`)

This freshly authored Apache-2.0 teaching skill guides engineers and coding agents through creating, updating, migrating, and validating **Open Knowledge Format (OKF) v0.3** knowledge bundles. It complements the official [OKF v0.3 Specification](https://okf.md/spec) and is cleanly distinct from upstream third-party generator skills.

## When to Use This Skill

Use `okf-bundle-author` whenever you need to:

1. Create a new OKF v0.3 bundle directory or add concept files (`BigQuery Table`, `Metric`, `Policy`, `Attested Computation`, `Executor Skill`).
2. Author or edit concept YAML frontmatter while preserving strict YAML 1.2 scalar semantics and RFC 3339 timestamps.
3. Upgrade legacy OKF v0.2 bundles or v0.2 Knowledge Catalog Context Sets to OKF v0.3 without losing extension metadata.
4. Run deterministic validation with [`scripts/validate.py`](scripts/validate.py) before committing bundle changes or syncing to Google Cloud Knowledge Catalog.

## Core Authoring Workflow

Follow this six-step sequence on every bundle edit:

1. **Classify every file before writing it.** Place concept files in semantic subdirectories (`tables/`, `metrics/`, `computations/`, `policies/`, `skills/`, `attesters/`). Keep root `index.md` as the bundle manifest (`okf_version: "0.3"`), keep every subdirectory `index.md` strictly frontmatter-free, and keep `log.md` strictly frontmatter-free with newest-first `## YYYY-MM-DD` headings.
2. **Author strict YAML 1.2 Core Schema frontmatter.** Quote strings such as `"yes"`, `"no"`, `"on"`, `"off"`, `"y"`, `"n"`, and date literals (`"2027-12-31"`). Use only lowercase `true` or `false` for booleans, never use YAML aliases (`&anchor` / `*alias`), never duplicate keys, and keep every file under `1 MiB` (`64 KB` frontmatter cap).
3. **Record the five first-class properties accurately.**
   - **Provenance (`generated`, `sources`):** Always include `generated.by` (for example `okf-enricher/0.3`) and `sources[].resource`. Reference supporting claims in prose with Markdown footnotes.
   - **Verification (`verified`):** Never fabricate `verified` entries during automated authoring or enrichment. Only a genuine reviewer or verification pipeline may append `{by, at}` entries using valid actor schemes (`human:`, `team:`, `process:`, or `producer/version`).
   - **Freshness (`stale_after`):** Use strict RFC 3339 (`YYYY-MM-DD` or full offset datetime such as `2027-12-31T00:00:00Z`; never naive datetimes without a UTC offset).
   - **Lifecycle (`status`, `superseded_by`):** Use `stable`, `draft`, or `deprecated`. When deprecating a concept, set `status: deprecated` and point `superseded_by` to the replacement concept using a file-relative path.
   - **Extensions (`x-*`):** Store domain-specific metadata under `x-` prefixed keys so downstream consumers preserve them verbatim.
4. **Use file-relative links exclusively.** Every Markdown link inside a concept body must resolve relative to the current file (for example `../tables/orders.md`), stay inside the bundle root, avoid hidden dot-prefixed segments, and avoid unsafe URI schemes.
5. **Respect the trivial-edit rule and non-shrinkage invariants.** Do not bump `generated.at` for whitespace, formatting, or link-path-only cleanups, because bumping `generated.at` turns prior verifications historical (`I204`). When enriching an existing concept, never remove `# Schema` / `## Schema` sections or existing `sources` entries.
6. **Validate deterministically before saving or publishing.** Run the bundled validator wrapper:
   ```bash
   python3 scripts/validate.py /path/to/bundle
   python3 scripts/validate.py /path/to/bundle --json
   python3 scripts/validate.py /path/to/bundle --strict
   ```

## Authoring `Attested Computation` Contracts

When authoring a sanctioned query concept (`type: Attested Computation`):

- Declare `runtime: bigquery` (non-BigQuery runtimes such as `python`, `postgres`, `dbt`, or `looker` are inspect-only in this workshop).
- Declare typed `parameters` (`name`, `type`, `required`, optional `default`) and bind them via BigQuery named `@param` placeholders rather than string interpolation.
- Place the read-only `SELECT` or `WITH` query inside a fenced SQL block under `## Computation` (or link an in-bundle SQL file via `computation:`).
- Declare both `executor` (pointing to an executor skill) and `attester` (pointing to a deterministic attester script such as `../attesters/sql_equality.py`).

## Reference Material & Bundled Script

- Conformance rules, normalization details, and diagnostic codes: [`references/spec-rules.md`](references/spec-rules.md)
- Deterministic validator CLI wrapper: [`scripts/validate.py`](scripts/validate.py)
- Official specification and validator reference: [OKF Specification](https://okf.md/spec), [OKF Quickstart](https://okf.md/quickstart), [OKF Validator](https://okf.md/validator)

---

*License: Apache-2.0 — Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)).*
