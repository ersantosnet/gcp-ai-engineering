# Cheatsheet 01 — YAML 1.2, Frontmatter & Bundle Conformance

## Hard Resource & Parser Limits (`okf_lab/parser.py`)

| Guardrail | Limit / Rule | Error Code | Why It Exists |
| :--- | :--- | :---: | :--- |
| Total file size | `<= 1_048_576` bytes (`1 MiB`) checked via `stat().st_size` before reading | `FILE_TOO_LARGE` | Prevents memory exhaustion on binary blobs or oversized Markdown files |
| Raw frontmatter size | `<= 65_536` bytes (`64 KB`) UTF-8 | `FRONTMATTER_TOO_LARGE` | Bounds YAML parse time and RAM before loading |
| YAML schema | **YAML 1.2 core schema** (`YAML12SafeLoader`) | `INVALID_FRONTMATTER` | Keeps `yes`/`no`/`on`/`off`/`y`/`n` as strings; only `true`/`false` parse as `bool` |
| Duplicate mapping keys | Strictly forbidden | `DUPLICATE_KEY` | Blocks ambiguous silent override of `status`, `stale_after`, or `verified` |
| Anchors & aliases | Strictly forbidden | `YAML_ALIAS_FORBIDDEN` | Eliminates billion-laughs quadratic/exponential expansion bombs |
| Custom YAML tags | Strictly forbidden (`!!python/object`, etc.) | `YAML_TAG_FORBIDDEN` | Blocks arbitrary code/object deserialization |
| Nesting & node count | `MAX_YAML_DEPTH = 16`, `MAX_YAML_NODES = 2_000` | `YAML_DEPTH_EXCEEDED` | Bounds tree depth and node allocation |
| Giant integers | Catches Python `int_max_str_digits` (`4,300` digits) | `INVALID_FRONTMATTER` | Prevents quadratic decimal conversion DoS |

## Concept Frontmatter Fields (`SPEC.md` §4)

| Field | Required? | Normalization / Exact Rule |
| :--- | :---: | :--- |
| `type` | **Yes** (sole required key) | Open string (e.g., `BigQuery Table`, `Metric`, `Policy`). Sole normative type: `Attested Computation`. |
| `title` | Optional | Human-readable display name. |
| `description` | Optional | One-line summary reused verbatim in generated `index.md` entries. |
| `resource` | Optional | Canonical URI of the underlying system asset. |
| `tags` | Optional | Normalized to list; scalar string stays a 1-element list (never split on commas). |
| `sources` | Optional | List of `{ resource (req), id, title, author, usage_count, last_modified }`; single dict normalized to 1-element list. |
| `usage_window` | Optional | Sibling `{ from, to }` RFC 3339 date range scoping `sources[].usage_count`. |
| `generated` | Optional | `{ by (req), at (opt) }`; `at` bumps only on semantic edits (trivial-edit rule). |
| `verified` | Optional | List of `{ by (req), at (req) }` events; single dict normalized to 1-element list. |
| `status` | Optional | `draft`, `stable` (default when absent), `deprecated`; unknown values treated as non-current. |
| `superseded_by` | Optional | File-relative or leading-`/` bundle-root path to replacement concept (when `status: deprecated`). |
| `stale_after` | Optional | Absolute RFC 3339 timestamp (`now >= stale_after` -> stale; malformed fails non-fresh). |
| `x-<producer>-<name>` | Optional | Extension keys allowed at every nesting level; must be preserved verbatim on edits. |

- **Absent-key normalization:** `null`, `""`, and `[]` are normalized as absent keys.
- **RFC 3339 timestamps (`generated.at`, `verified[].at`, `stale_after`, `sources[].last_modified`, `usage_window.from/to`):** Must be full datetime with explicit UTC offset (`2026-06-30T14:00:00Z` or `+00:00`) or date-only `YYYY-MM-DD` (interpreted as `00:00:00Z`). Naive datetimes without offset fail with `INVALID_TIMESTAMP`.

## Bundle File Classification & Confinement (`okf_lab/paths.py`)

| File Pattern | Classification | Frontmatter Allowed? | Conformance Impact |
| :--- | :--- | :---: | :--- |
| Root `index.md` | `reserved_index` | **Yes** (`okf_version: "0.3"`, `title`, `description`, `license`, `x-*`) | Marks bundle root; never counted as a concept |
| Subdirectory `index.md` | `reserved_index` | **No** (`E201` if present) | Directory listing only |
| Any `log.md` | `reserved_log` | **No** (`E202` if present) | Newest-first `## YYYY-MM-DD` entries (`**Creation**`, `**Update**`, `**Deprecation**`) |
| `.md` with non-empty `type` | `concept` | **Yes** | Concept ID is POSIX path from bundle root without `.md` |
| `.md` without `type` / frontmatter | `non_concept` | Optional | Skipped; emits non-fatal warning `W120` (fails only under `--strict`) |
| Non-`.md` file | `asset` | N/A | Linked or embedded asset (scripts, SQL, diagrams) |
| Dot-prefixed path (`.git`, `.env`) | `hidden` | N/A | Excluded from bundle; rejected during link resolution |

- **Containment check:** Always resolve symlinks via `os.path.realpath()` and enforce `os.path.commonpath([root_real, cand_real]) == root_real` to block `..`, escaping symlinks, and sibling prefixes (`/bundle-evil`).
- **v0.3 link resolution:** Relative paths resolve from the **containing file's directory**; leading-`/` paths resolve from the **bundle root**; non-file URI schemes (`javascript:`, `data:`, `file:`, `http:`, `https:`) are rejected for local concept resolution; no `[[wikilinks]]`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
