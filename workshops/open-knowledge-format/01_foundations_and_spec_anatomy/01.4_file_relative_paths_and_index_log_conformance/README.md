# Lesson 01.4 — File-Relative Paths & Index/Log Conformance

One of the highest-impact breaking changes between OKF v0.2 and **OKF v0.3** is how intra-bundle links resolve. In v0.2, links without a leading slash resolved from the bundle root—which broke every time a human clicked a link in GitHub, VS Code, or a Markdown previewer. OKF v0.3 aligns completely with standard Markdown: relative paths resolve from the **containing file's directory**, leading-`/` paths resolve explicitly from the **bundle root**, percent-encoded characters decode before containment checks, and proprietary `[[wikilinks]]` are excluded. Alongside link rules, v0.3 enforces crisp conformance boundaries for root `index.md`, frontmatter-free subdirectory `index.md` (`E201`), and frontmatter-free newest-first `log.md` (`E202`).

**Foundations Bridge:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) shows how a clean, hierarchical concept index organizes a large multi-domain reference corpus so both humans and agents locate authoritative definitions in two hops.

## 🧠 Intuition First

Think of an OKF v0.3 bundle as a small static website checked into Git. When you open `metrics/gross-margin.md` on GitHub and click a link to `Orders`, GitHub expects `../tables/orders.md` (relative to `metrics/`), **not** `tables/orders.md` (which resolves to the non-existent `metrics/tables/orders.md`).

Three practical rules keep every link, directory guide, and changelog durable whether the bundle lives in Git, a tarball, or a cloud bucket:

1. **Standard File-Relative Links by Default:** Inside `metrics/gross-margin.md`, sibling concepts use `revenue.md` and parent-sibling concepts use `../tables/orders.md`. Reserve leading-`/` paths (`/tables/orders.md`) only for explicit bundle-root references when tooling supports them.
2. **Metadata Lives Only at Root `index.md`:** The root `index.md` declares `okf_version: "0.3"`, `title`, `description`, and `license`, anchoring the bundle boundary inside a monorepo. Every subdirectory `index.md` (`tables/index.md`, `metrics/index.md`) is purely a frontmatter-free directory listing (`E201` if frontmatter appears).
3. **Append-Only Auditability Outside Git (`log.md`):** When a bundle is exported as a tarball or synced to object storage, Git history disappears. A frontmatter-free `log.md` ordered newest-first under `## YYYY-MM-DD` headings preserves creation, update, and deprecation history cleanly (`E202` on frontmatter or reversed dates).

```mermaid
flowchart TB
    LINK["Raw Markdown Link Target in Source Concept"] --> STRIP["1. Strip #fragment and ?query, Percent-Decode"]
    STRIP --> SCHEME["2. Reject Forbidden Schemes (javascript:, data:, file:, http:)"]
    SCHEME --> BASE{"Starts With Leading / ?"}
    BASE -->|"Yes"| ROOT["Resolve Against Bundle Root"]
    BASE -->|"No"| REL["Resolve Against Source File Directory"]
    REL -->|"Missing AND allow_v02_root_fallback=True"| FALLBACK["Fallback to Bundle Root (v0.2 Migration Only)"]
    ROOT & REL & FALLBACK --> GATE["3. Enforce ensure_within_bundle (commonpath + No Dotfiles)"]
    GATE -->|"Escapes or Dotfile"| ERR["Raise PathSecurityError (Validator E230)"]
    GATE -->|"Contained"| EXISTS{"Target Exists on Disk?"}
    EXISTS -->|"Yes"| OK["Valid OKF v0.3 Link"]
    EXISTS -->|"No"| WARN["Validator Warning W130"]
```

## OKF v0.3 Link Resolution Rules (`okf_lab.paths.resolve_okf_link`)

`resolve_okf_link(bundle_root, source_file, raw_target, *, allow_v02_root_fallback=False)` implements the exact OKF v0.3 resolution pipeline:

| Link Inside `metrics/gross-margin.md` | Resolution Behavior in v0.3 | Result |
| :--- | :--- | :--- |
| `` `revenue.md#calculation` `` | Strips `#calculation`; resolves relative to `metrics/` | `metrics/revenue.md` |
| `` `../tables/orders.md` `` | Traverses up one folder inside bundle; resolves to `tables/` | `tables/orders.md` |
| `` `/tables/orders.md` `` | Leading `/` resolves explicitly from `bundle_root` | `tables/orders.md` |
| `` `gross%2Dmargin.md` `` | Percent-decodes via `urllib.parse.unquote()` before containment | `metrics/gross-margin.md` |
| `` `tables/orders.md` `` (v0.2 style) | Resolves to `metrics/tables/orders.md` (missing -> `W130`); resolves to `tables/orders.md` **only** when `allow_v02_root_fallback=True` | Emits `W130` in pure v0.3 mode |
| `` `../../outside.md` `` or `` `%2e%2e/%2e%2e/etc/passwd` `` | Decoded traversal escapes `bundle_root` | Raises `PathSecurityError` (`E230`) |
| `` `javascript:alert(1)` `` / `` `file:///etc/hosts` `` | Non-file URI scheme rejected before touching disk | Raises `PathSecurityError` (`E230`) |
| `` `[[orders]]` `` (Obsidian wikilink) | Not a standard CommonMark link; excluded from OKF v0.3 | Invisible to portable link validators |

> [!TIP]
> **Portable Markdown Hygiene:** Stick to standard file-relative links (`../tables/orders.md`) inside Markdown bodies rather than leading-`/` bundle-root paths. Standard file-relative links work natively in GitHub, VS Code, Jupyter, static site generators, and strict repository link checkers alike.

## Root `index.md`, Subdirectory `index.md`, and `log.md` Conformance

OKF v0.3 enforces clear structural contracts on reserved navigation and audit files:

| File | YAML Frontmatter Allowed? | Required Format | Validator Error on Violation |
| :--- | :---: | :--- | :--- |
| **Root `index.md`** | **Yes** (bundle metadata) | `okf_version: "0.3"`, `title`, `description`, optional `license` and `x-*`, plus directory links | YAML parse errors (`E100`–`E106`) |
| **Subdirectory `index.md`** | **Never** | Plain Markdown heading + bullet list of child subdirectories and concepts | **`E201`** (`Subdirectory index.md must not contain YAML frontmatter`) |
| **Bundle `log.md`** | **Never** | Level-2 ISO dates `## YYYY-MM-DD` ordered strictly **newest-first**, conventionally prefixing bullets with `**Creation**`, `**Update**`, or `**Deprecation**` | **`E202`** (frontmatter present, malformed `##` heading, invalid calendar date, or ascending/out-of-order date) |

`okf_lab.scanner.regenerate_indexes(bundle_root, dry_run=True)` automates safe index maintenance: it preserves existing root `index.md` frontmatter (defaulting `okf_version: "0.3"`), renders deterministic bullet lists across every subdirectory, and guarantees every subdirectory `index.md` stays strictly frontmatter-free.

### Anatomy of Conformant `index.md` vs. `log.md` Files

Compare the exact structure of the three reserved file roles inside `data/bundles/acme_retail_v03/`:

**1. Bundle-root `index.md` (frontmatter allowed and expected):**

```markdown
---
okf_version: "0.3"
title: Acme Retail Analytics Knowledge Bundle
description: Portable OKF v0.3 reference bundle for Acme Retail analytics.
license: "Apache-2.0"
---

# Acme Retail Analytics Knowledge Bundle

- [Tables](tables/index.md) — Core BigQuery warehouse tables and schema contracts.
- [Metrics](metrics/index.md) — Certified KPIs and deprecated legacy definitions.
```

**2. Subdirectory `metrics/index.md` (strictly frontmatter-free; `E201` if `---` appears):**

```markdown
# Metrics

- [Net Revenue](revenue.md) — Completed-order merchandise net revenue.
- [Gross Margin](gross-margin.md) — Certified 4-component COGS gross margin.
- [Gross Margin (Legacy)](gross-margin-legacy.md) — Deprecated 1-component formula.
```

**3. Bundle `log.md` (strictly frontmatter-free, newest-first `## YYYY-MM-DD`; `E202` on reversal):**

```markdown
# Acme Retail Bundle Change Log

## 2026-11-20

- **Creation** Added draft policy Revenue Recognition Policy pending sign-off.

## 2026-10-15

- **Deprecation** Deprecated legacy gross margin after finance COGS reconciliation.
```

Notice why `log.md` forbids frontmatter and enforces descending date order: an agent or reviewer reading only the first 25 lines of `log.md` immediately learns the most recent breaking changes, deprecations, and schema updates without scanning historical entries from years ago.

## Code Walkthrough (`okf_lab.paths`, `okf_lab.validator`, `okf_lab.scanner`)

```python
from pathlib import Path
from okf_lab.paths import PathSecurityError, resolve_okf_link
from okf_lab.scanner import regenerate_indexes
from okf_lab.validator import validate_bundle

bundle = Path("data/bundles/acme_retail_v03")
source = bundle / "metrics" / "gross-margin.md"

# 1. File-relative, fragment-stripped, leading-slash, and percent-encoded resolution
p_rel = resolve_okf_link(bundle, source, "../tables/orders.md#schema")
p_root = resolve_okf_link(bundle, source, "/tables/orders.md")
p_enc = resolve_okf_link(bundle, source, "gross%2Dmargin.md")
assert p_rel == p_root and p_enc == source.resolve()

# 2. v0.2 bundle-root style requires explicit fallback flag
p_v03 = resolve_okf_link(bundle, source, "tables/orders.md", allow_v02_root_fallback=False)
p_v02 = resolve_okf_link(bundle, source, "tables/orders.md", allow_v02_root_fallback=True)
assert not p_v03.exists() and p_v02 == p_rel

# 3. Preview regenerated indexes without mutating disk
previews = regenerate_indexes(bundle, dry_run=True)
assert previews["index.md"].startswith("---")
assert not previews["tables/index.md"].startswith("---")
```

## 💥 Break-It Lab: Four Link, Index & Log Violations

Run `demo.py` to build a temporary bundle and deliberately trigger four real conformance defects caught by `validate_bundle()`:

1. **Subdirectory `index.md` Frontmatter (`E201`):** Adding `---\ntitle: Tables\n---` to `tables/index.md` fails validation with `E201`.
2. **Chronologically Reversed `log.md` (`E202`):** Placing `## 2026-10-15` *below* `## 2026-09-01` (oldest-first) or adding frontmatter to `log.md` triggers `E202`.
3. **Percent-Encoded Escape & Forbidden Scheme (`E230`):** Encoding `../` as `%2e%2e/%2e%2e/etc/hosts` or embedding a `javascript:` URI fails immediately with `PathSecurityError` / `E230`.
4. **Dangling Relative Link (`W130`):** Linking to a moved or misspelled file (`../tables/missing.md`) emits warning `W130`, failing `--strict` CI gates before merge.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Exercises file-relative, leading-`/`, fragment, percent-encoded, and v0.2-fallback links on `acme_retail_v03`, previews `regenerate_indexes()`, and runs all 4 Break-It defects (`E201`, `E202`, `E230`, `W130`). |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook exploring v0.3 link resolution, percent-decoding security, `index.md`/`log.md` conformance, and index regeneration. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `resolve_link_matrix`, `audit_index_and_log_rules`, and `preview_regenerated_indexes`. |
| [`solution.py`](./solution.py) | Complete reference solution exercising `okf_lab.paths`, `okf_lab.validator`, and `okf_lab.scanner` offline (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.4_file_relative_paths_and_index_log_conformance/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.4_file_relative_paths_and_index_log_conformance/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Links, `index.md`, and `log.md` Rules | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Spec Summary (`okf.md/spec`) | [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |
| Reference Index Builder | [Upstream `src/reference_agent/bundle/index.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/index.py) |
| Upstream Acme Retail `log.md` | [Upstream `bundles/acme_retail/log.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/log.md) |

## End of Module 01

You have mastered the structural foundation of OKF v0.3: open concept taxonomy, 6-class file boundaries, `os.path.commonpath` confinement, hardened YAML 1.2 parsing, strict RFC 3339 timestamps, and portable file-relative links. Return to the [Module 01 Overview](../README.md) or advance to [Module 02 — Provenance, Trust, Freshness & Lifecycle](../../02_provenance_trust_freshness_and_lifecycle/README.md).

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
