# Lecture 01 — Foundations & Open Knowledge Format (OKF) v0.3 Spec Anatomy

**Module:** [01 — Foundations & Spec Anatomy](../01_foundations_and_spec_anatomy/README.md) · **Companion Labs:** `01.1`–`01.4` · **ADR:** [ADR-01](../architectures/01_adr_yaml12_and_bundle_boundaries.md) · **Cheatsheet:** [01 — YAML 1.2 & Frontmatter Rules](../cheatsheets/01_yaml12_and_frontmatter_rules.md) · **Estimated Study Time:** 60 minutes

AI agents rarely fail because they lack syntax fluency. They fail because organizational knowledge — which table is canonical, which cost components belong in gross margin, when a policy expires, and who verified a metric — is scattered across ephemeral chat threads, wiki pages, and proprietary UI silos. This chapter introduces the **Open Knowledge Format (OKF) v0.3** specification (`SPEC.md`, released November 18, 2026) from first principles, detailing bundle anatomy, file classification, hardened YAML 1.2 parsing, RFC 3339 timestamp discipline, and file-relative path containment.

## Learning Objectives

After studying this chapter and completing Lessons `01.1` through `01.4`, you will be able to:

1. Position OKF v0.3 cleanly alongside `AGENTS.md` and `SKILL.md` and distinguish OKF's five first-class properties from its explicit non-goals.
2. Classify every file inside a Knowledge Bundle (`concept`, `non_concept`, `reserved_index`, `reserved_log`, `asset`, `hidden`) and enforce `os.path.commonpath` symlink and sibling-prefix confinement (`F-03`).
3. Build a hardened `YAML12SafeLoader` that strips PyYAML 1.1 `yes`/`no`/`on`/`off` coercions, enforces dual `1 MiB` file and `64 KB` frontmatter caps, blocks duplicate keys, alias bombs, and custom tags, and validates strict RFC 3339 timestamps.
4. Resolve OKF v0.3 file-relative versus bundle-root (`/`) links, normalize absent/scalar list fields, preserve `x-<producer>-<name>` extension keys, and maintain conformant root `index.md`, subdirectory `index.md`, and newest-first `log.md` files.

## First-Principles Mental Model

Modern agent harnesses converge on three orthogonal Markdown conventions. Mixing them into one monolithic system prompt produces fragile context that cannot be versioned, tested, or reused across tools.

| File Convention | Core Question Answered | Primary Lifecycle | Example Artifact |
| :--- | :--- | :--- | :--- |
| **`AGENTS.md`** | *How should the agent behave?* | Repository engineering policy | Code review gates, git hygiene, approval rules |
| **`SKILL.md`** | *How do we perform a repeatable procedure?* | Procedural playbook + scripts | `skills/okf-bundle-author/`, `skills/okf-trust-consumer/` |
| **OKF v0.3 Bundle** | *What exists and what do we know?* | Versioned organizational facts | `tables/orders.md`, `metrics/gross-margin.md`, `computations/gross-margin-period.md` |

OKF v0.3 follows a **zero-ceremony portability** invariant: if you can run `cat` on a file, you can read OKF; if you can run `git clone`, you can distribute a bundle. No mandatory server, database, or proprietary SDK is required to parse or consume a bundle.

```mermaid
flowchart LR
    GIT["Git Repo or Tarball Bundle"] --> WALK["Bundle Containment Gate (commonpath + no dotfiles)"]
    WALK --> CLASS["File Classifier (index.md, log.md, concept, non_concept, asset)"]
    CLASS --> CAP["Dual Caps: 1 MiB File and 64 KB Frontmatter"]
    CAP --> YAML["YAML 1.2 SafeLoader (No 1.1 Bools, Aliases, Tags, Duplicate Keys)"]
    YAML --> NORM["Normalization (RFC 3339, Scalar Lists, Preserve x- Extensions)"]
    NORM --> DOC["Typed OkfDocument Ready for Trust and Scanning"]
```

### Open Type System vs. Normative Core

OKF v0.3 deliberately avoids a closed global taxonomy. Every concept document requires **exactly one** mandatory frontmatter field: `type`. Producers freely invent domain-relevant types (`BigQuery Table`, `Metric`, `Policy`, `API Endpoint`, `Playbook`, `Executor Skill`), and conformant consumers must accept unknown `type` values without error.

Only **one** type carries normative contract fields in `SPEC.md`: **`type: Attested Computation`**, which adds structured execution and deterministic verification metadata covered in [Lecture 04](04_attested_computations_and_runtime_verification.md).

### Explicit Non-Goals of OKF v0.3

Understanding what OKF refuses to standardize prevents over-engineering:

- It does **not** define a closed ontology or global registry of concept types.
- It does **not** mandate a serving engine, vector store, or runtime query protocol.
- It does **not** replace physical data-serialization schemas such as Avro, Protobuf, JSON Schema, or OpenAPI.
- It does **not** define an attester ABI, sandboxing protocol, attestation cache, or typed relationship graph in v0.3 (all remain explicitly deferred in `SPEC.md` §12).

## Knowledge Bundle Directory Layout & File Classification

A **Knowledge Bundle** is a self-contained directory tree. Only the directory hierarchy encodes parent/child containment; Markdown links represent untyped, directed relationships across concepts.

```text
data/bundles/acme_retail_v03/
├── index.md                         # Bundle-root metadata (okf_version: "0.3", title, description, license)
├── log.md                           # Chronological audit trail (strictly NO frontmatter)
├── README.md                        # Non-concept .md without type: (skipped with warning W120)
├── tables/
│   ├── index.md                     # Subdirectory listing (strictly NO frontmatter)
│   └── orders.md                    # Concept ID: tables/orders
├── metrics/
│   ├── index.md                     # Subdirectory listing (strictly NO frontmatter)
│   ├── revenue.md                   # Concept ID: metrics/revenue
│   ├── gross-margin.md              # Concept ID: metrics/gross-margin
│   └── gross-margin-legacy.md       # Concept ID: metrics/gross-margin-legacy
├── computations/
│   ├── index.md
│   ├── revenue-ytd.md               # type: Attested Computation
│   └── gross-margin-period.md       # type: Attested Computation
├── policies/
│   ├── index.md
│   ├── margin-standard.md
│   └── revenue-recognition.md
├── skills/
│   ├── index.md
│   └── run-on-bq.md
└── attesters/
    ├── index.md
    └── sql_equality.py              # Non-.md asset
```

### The Six Deterministic File Classes (`okf_lab/paths.py`)

`classify_bundle_file()` assigns every path inside a bundle root to one of six mutually exclusive classes:

| Class | Matching Rule | Concept? | Conformance Rule |
| :--- | :--- | :---: | :--- |
| `reserved_index` | Filename is `index.md` at any level | Never | Frontmatter allowed **only** at bundle root (`okf_version`, `title`, `description`, `license`, `x-*`); subdirectory `index.md` frontmatter triggers error **`E201`**. |
| `reserved_log` | Filename is `log.md` at any level | Never | Must contain **zero** frontmatter; entries must use newest-first `## YYYY-MM-DD` headings (`E202` on violation). |
| `hidden` | Any path segment begins with `.` (`.git`, `.env`, `.hidden`) | Never | Excluded from bundle traversal and rejected if targeted by a link. |
| `asset` | Any visible file not ending in `.md` (`.py`, `.sql`, `.png`) | Never | May be linked or referenced by `computation` or `attester.resource`, never parsed as frontmatter. |
| `concept` | Visible non-reserved `.md` with YAML frontmatter containing a non-empty `type` | **Yes** | Concept ID is POSIX path relative to bundle root without `.md` (e.g., `metrics/gross-margin`). |
| `non_concept` | Visible non-reserved `.md` lacking frontmatter or lacking `type` (e.g., `README.md`, `CONTRIBUTING.md`) | No | Skipped cleanly; validator emits non-fatal warning **`W120`** (passes default validation, fails `--strict`). |

### Bundle Containment Against Path Traversal & Sibling-Prefix Escapes (`F-03`)

A classic security bug in directory walkers is checking containment with string prefixes:

```python
# VULNERABLE: "/tmp/bundle-evil/secret.md".startswith("/tmp/bundle") is True!
assert str(candidate.resolve()).startswith(str(bundle_root.resolve()))
```

`okf_lab/paths.py` enforces confinement using `os.path.realpath()` (which expands symlinks across the entire path) paired with `os.path.commonpath()`:

```python
import os
from pathlib import Path
from okf_lab.paths import PathSecurityError, is_hidden_path

def ensure_within_bundle(bundle_root: Path, candidate: Path) -> Path:
    root_real = os.path.realpath(bundle_root)
    cand_real = os.path.realpath(candidate)
    if os.path.commonpath([root_real, cand_real]) != root_real:
        raise PathSecurityError(f"Path escapes bundle root: {candidate}")
    rel = Path(os.path.relpath(cand_real, root_real))
    if is_hidden_path(rel):
        raise PathSecurityError(f"Hidden dot-segment rejected: {rel}")
    return Path(cand_real)
```

This single gate eliminates four traversal classes simultaneously: `../` directory escape, sibling-prefix bypass (`/bundle-evil`), symlinks pointing outside the bundle, and hidden dotfile disclosure (`.env`, `.git/config`).

## Hardened YAML 1.2 Frontmatter Parsing

Frontmatter must appear at byte zero delimited by `---` on its own line at start and end, and must parse as a **YAML 1.2 mapping** under the core schema.

### Why Python's Default `yaml.safe_load()` Violates OKF v0.3

PyYAML implements **YAML 1.1**, which introduces five distinct failure modes when parsing untrusted or cross-language OKF bundles:

1. **Boolean Coercion ("Norway Problem"):** Unquoted strings `yes`, `no`, `on`, `off`, `y`, `n` become Python `bool` values (`country: NO` -> `False`, `tags: [on, off]` -> `[True, False]`). YAML 1.2 restricts booleans strictly to `true`/`false` (case variants `True`/`False`/`TRUE`/`FALSE`).
2. **Implicit Timestamp Objects:** PyYAML silently parses `2026-06-30` into `datetime.date` and `2026-06-30T14:00:00` (missing UTC offset!) into a naive `datetime.datetime`, erasing whether the source string conformed to RFC 3339.
3. **Silent Duplicate Keys:** A malicious or accidental second `status: stable` key silently overwrites an earlier `status: deprecated` key.
4. **Alias Bombs (Billion Laughs):** YAML anchors (`&a`) and aliases (`*a`) allow a few hundred bytes of frontmatter to expand into gigabytes of nested lists in RAM (`CWE-776`).
5. **Giant Integer String DoS:** A `5,000`-digit unquoted numeric literal triggers Python's `int_max_str_digits` (`4,300` digits) `ValueError` unless caught and converted to a structured parse error.

### Dual Resource Caps & `YAML12SafeLoader` (`okf_lab/parser.py`)

Before reading a file from disk, `parse_okf_file()` inspects `stat().st_size` to reject files exceeding **`MAX_FILE_BYTES = 1_048_576` (`1 MiB`)** with `OkfParseError(code="FILE_TOO_LARGE")`. After splitting frontmatter, `parse_okf_text()` enforces **`MAX_FRONTMATTER_BYTES = 65_536` (`64 KB`)** (`FRONTMATTER_TOO_LARGE`) before invoking `yaml.load(raw_fm, Loader=YAML12SafeLoader)` on a single line.

`YAML12SafeLoader` enforces all five structural protections in `O(n)` linear time:

- Removes YAML 1.1 implicit boolean resolvers (`yes`/`no`/`on`/`off`/`y`/`n` stay `str`) and implicit timestamp resolvers (timestamps stay exact `str`).
- Raises `DUPLICATE_KEY` if any key repeats within a mapping.
- Raises `YAML_ALIAS_FORBIDDEN` if any anchor or alias node is encountered.
- Raises `YAML_TAG_FORBIDDEN` on custom tags such as `!!python/object/apply:os.system`.
- Enforces `MAX_YAML_DEPTH = 16` and `MAX_YAML_NODES = 2_000` (`YAML_DEPTH_EXCEEDED`).

### Strict RFC 3339 Timestamps & Normalization Rules

All six OKF timestamp fields — `generated.at`, `verified[].at`, `stale_after`, `sources[].last_modified`, `usage_window.from`, and `usage_window.to` — pass through `parse_rfc3339()`:

- **Accepted:** Date-only `YYYY-MM-DD` (interpreted as `00:00:00Z` UTC) and full date-time with explicit offset (`2026-11-18T09:30:00Z` or `2026-11-18T09:30:00-05:00`).
- **Rejected (`INVALID_TIMESTAMP`):** Naive datetimes (`2026-11-18T09:30:00`), non-string integers/dates, and invalid calendar dates (`2026-02-30`).

`normalize_frontmatter()` applies OKF v0.3's absent-key and single-item normalization rules (`SPEC.md` §11):

- Values equal to `None`, `""`, or `[]` are normalized as **absent keys**.
- Single scalar or dict values in `tags`, `sources`, `verified`, and `parameters` are wrapped into a 1-element list. Crucially, a scalar `tags: "retail, finance"` becomes `["retail, finance"]` — consumers must **never** split scalar tags on commas.
- Producer extension keys matching `x-<producer>-<name>` (permitted at any nesting level, including inside `sources`, `generated`, `verified`, `executor`, and `attester`) and all unknown keys are preserved verbatim across edits.

## File-Relative Link Resolution, `index.md`, and `log.md`

### OKF v0.3 Link Resolution (Breaking Change from v0.2)

In OKF v0.2, paths without a leading slash resolved from the bundle root. In **OKF v0.3**, relative paths resolve from the **containing file's directory** so links work natively in GitHub, VS Code, and Obsidian, while leading-`/` paths resolve explicitly from the bundle root:

| Link Inside `metrics/gross-margin.md` | Resolution Base in v0.3 | Resolved Path |
| :--- | :--- | :--- |
| `[Orders](../tables/orders.md)` | Containing file (`metrics/`) | `tables/orders.md` |
| `[Orders](/tables/orders.md)` | Bundle root | `tables/orders.md` |
| `[Revenue](revenue.md#formula)` | Containing file (`metrics/`) | `metrics/revenue.md` (fragment `#formula` stripped) |
| `[Legacy](tables/orders.md)` | Containing file (`metrics/`) | Broken in v0.3 unless `allow_v02_root_fallback=True` for v0.2 bundles |

`resolve_okf_link()` strips `#fragment` and `?query`, percent-decodes via `urllib.parse.unquote`, rejects non-file URI schemes (`http:`, `https:`, `javascript:`, `data:`, `file:`, `vbscript:`), rejects `[[wikilinks]]`, and passes the candidate through `ensure_within_bundle()`.

### Root `index.md`, Subdirectory `index.md`, and `log.md`

Only the **bundle-root `index.md`** may carry YAML frontmatter (`okf_version: "0.3"`, `title`, `description`, `license`, and optional `x-*`). That frontmatter block also identifies the bundle root when an OKF bundle lives inside a subdirectory of a larger monorepo. Every subdirectory `index.md` must omit frontmatter (`E201`).

A **`log.md`** file provides an append-only chronological audit trail when bundles travel outside Git (such as tarballs or cloud storage snapshots). It must contain **no frontmatter** (`E202`) and order ISO 8601 date headings (`## YYYY-MM-DD`) strictly newest-first, conventionally prefixing bullet entries with `**Creation**`, `**Update**`, or `**Deprecation**`.

## Production Failure Modes & Break-It Diagnostics

| Failure Mode | Trigger Input | Expected `okf_lab` Result |
| :--- | :--- | :--- |
| YAML 1.1 boolean corruption | `tags: [yes, no, on, off]` | Preserved strictly as `["yes", "no", "on", "off"]` strings |
| Alias expansion DoS | `&a ["x", "x"]` / `*a` chain | Raises `OkfParseError(code="YAML_ALIAS_FORBIDDEN")` |
| Sibling-prefix escape | `../acme_retail_v03-evil/secret.md` | Raises `PathSecurityError` via `os.path.commonpath` |
| Frontmatter cap bypass | `70 KB` YAML block in a `100 KB` file | Raises `OkfParseError(code="FRONTMATTER_TOO_LARGE")` |
| Naive timestamp ambiguity | `stale_after: "2026-12-31T12:00:00"` | Raises `OkfParseError(code="INVALID_TIMESTAMP")` |
| Non-concept README in root | `README.md` without `type:` key | Classified as `non_concept`; emits `W120` warning (not error) |

## Self-Check Review Questions

1. **Why does OKF v0.3 enforce both a `1 MiB` total file cap and a `64 KB` frontmatter cap instead of a single file size cap?**
   <details><summary>Answer</summary>A concept document can legitimately carry hundreds of kilobytes of Markdown tables or reference documentation, whereas YAML frontmatter parsing allocates nested Python dictionaries and lists. Capping frontmatter independently at `64 KB` bounds parser CPU and heap allocation even on large Markdown files, while the `1 MiB` pre-read `stat().st_size` check blocks multi-gigabyte blobs from ever entering RAM.</details>
2. **If a bundle contains a `README.md` with no YAML frontmatter, is the bundle non-conformant?**
   <details><summary>Answer</summary>No. Under `SPEC.md` §11, `.md` files lacking frontmatter or lacking a `type` key are classified as `non_concept` and skipped by consumers. `validate.py` emits non-fatal warning `W120`, passing default validation (`strict=False`) and failing only under `--strict`.</details>
3. **Why does `ensure_within_bundle()` call `os.path.realpath()` and `os.path.commonpath()` instead of `Path.resolve()` plus `str.startswith()`?**
   <details><summary>Answer</summary>String prefix checks fail on sibling directories sharing a name prefix (`/bundle-evil` starts with `/bundle`). `os.path.commonpath()` compares normalized path components after `os.path.realpath()` resolves all symbolic links.</details>

## Official References

- [Open Knowledge Format Portal (`okf.md`)](https://okf.md/)
- [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md)
- [OKF Quickstart (`okf.md/quickstart`)](https://okf.md/quickstart)
- [Acme Retail Reference Bundle (`bundles/acme_retail/index.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/index.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
