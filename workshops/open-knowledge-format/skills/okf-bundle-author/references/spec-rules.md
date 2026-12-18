# OKF v0.3 Specification Rules & Validator Codes

Quick reference for authoring conformant Open Knowledge Format (OKF) v0.3 bundles with [`okf-bundle-author`](../SKILL.md). See the canonical [OKF Specification](https://okf.md/spec) for full normative details.

## Bundle File Classification

Every file inside a bundle root belongs to exactly one of six classes:

| Class | Matching Rule | Frontmatter Rule |
| :--- | :--- | :--- |
| `reserved_index` | Any `index.md` file | Root `index.md` carries bundle manifest frontmatter (`okf_version: "0.3"`); subdirectory `index.md` files MUST have zero frontmatter (`E201`). |
| `reserved_log` | `log.md` | Strictly zero frontmatter; level-2 headings MUST be `## YYYY-MM-DD` ordered newest-first (`E202`). |
| `concept` | Non-reserved `.md` with non-empty `type:` | Valid YAML 1.2 mapping frontmatter normalized by OKF rules. |
| `non_concept` | Non-reserved `.md` lacking frontmatter or `type:` | Emits warning `W120` (for example `README.md`); non-fatal unless `--strict`. |
| `asset` | Non-`.md` files (SQL, Python attesters, images) | Referenced via file-relative links inside the bundle root. |
| `hidden` | Any path with a dot-prefixed segment (`.git`, `.env`) | Ignored by scanners and forbidden as link targets (`E230`). |

## YAML 1.2, RFC 3339 & Normalization Rules

- **Size & complexity caps:** Maximum file size `1 MiB` (`1,048,576` bytes), maximum frontmatter `64 KB` (`65,536` bytes), maximum YAML nesting depth `16`, maximum YAML nodes `2,000`.
- **YAML 1.2 Core Schema:** Unquoted `yes`, `no`, `on`, `off`, `y`, and `n` remain strings; only `true`/`false` (case variants) parse as booleans. Duplicate mapping keys, YAML aliases/anchors, and custom tags (`!!python/object`) are hard errors.
- **Null/empty dropping:** Keys with `null`, `""`, or `[]` values are treated as absent.
- **List normalization:** Scalar or single-object values for `tags`, `sources`, `verified`, and `parameters` are wrapped into a 1-element list without splitting scalar strings on commas.
- **RFC 3339 strictness:** Timestamps (`stale_after`, `generated.at`, `verified[].at`, `sources[].last_modified`, `usage_window.from`, `usage_window.to`) MUST be `YYYY-MM-DD` (UTC midnight) or full offset date-time (`YYYY-MM-DDTHH:MM:SSZ` or `[+-]HH:MM`). Naive datetimes without offsets fail (`E212`).

## Validator Diagnostic Codes

| Code | Severity | Trigger Condition |
| :--- | :---: | :--- |
| `E100`–`E106` | Error | Missing root, file `> 1 MiB` (`E101`), frontmatter `> 64 KB` (`E102`), duplicate key (`E103`), YAML alias/anchor (`E104`), custom YAML tag (`E105`), depth/node cap (`E106`). |
| `E201` | Error | Subdirectory `index.md` contains YAML frontmatter. |
| `E202` | Error | `log.md` contains frontmatter, invalid `## YYYY-MM-DD` heading, or out-of-order dates. |
| `E210` | Error | `generated` block is missing non-empty `by`. |
| `E211` | Error | `verified[]` entry is missing non-empty `by` or `at`. |
| `E212` | Error | Invalid RFC 3339 timestamp string (including naive datetimes). |
| `E213` | Error | `sources[]` entry is missing non-empty `resource`. |
| `E220` | Error | `Attested Computation` concept is missing non-empty `runtime`. |
| `E230` | Error | Escaping bundle link (`..`/symlink), forbidden URI scheme, hidden dot-segment, or `superseded_by` cycle. |
| `W120` | Warning | Non-concept `.md` file without `type:` frontmatter (fails only under `--strict`). |
| `W130` | Warning | Broken in-bundle relative Markdown link or missing external `computation` file. |
| `W140` | Warning | `superseded_by` declared while `status` is not `deprecated`. |
| `W150` | Warning | Non-standard lifecycle `status` (treated as `unknown`) or ignored non-standard keys (`ttl`, `verified_at`, `replaced_by`). |
| `I204` | Info | Historical verification detected (`verified[].at < generated.at`); does not confer current trust. |
| `I205` | Info | Concept is stale (`now >= stale_after`). |
| `I206` | Info | `Attested Computation` is missing `attester` or a fenced computation block. |

## Lossless v0.2 to v0.3 Migration Checklist

When upgrading OKF v0.2 bundles or v0.2 Knowledge Catalog Context Sets:

1. Treat tool-managed `catalog.yaml` as strictly read-only.
2. Convert v0.2 `provenance` into `generated: {by, at}` plus `sources[]`, recording `x-okf-migrated-from: "0.2"`.
3. Convert boolean `verified: true` + `attestation` into `verified: [{by: "team:<attestation>", at: "<date>"}]`.
4. Rewrite bundle-root links into file-relative links, preserve all `x-*` and unknown keys verbatim, and run [`scripts/validate.py`](../scripts/validate.py) to confirm `ok=True`.

---

*License: Apache-2.0 — Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)).*
