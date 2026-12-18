# Module 01 — Foundations & Spec Anatomy

Module 01 builds the foundational layer of the **Open Knowledge Format (OKF) v0.3** specification (`SPEC.md`, released November 18, 2026). Rather than stuffing business definitions, table schemas, and tribal warnings into a monolithic system prompt, you will structure organizational knowledge as plain UTF-8 Markdown files with hardened YAML 1.2 frontmatter, deterministic file classification, strict symlink and sibling-prefix bundle containment, RFC 3339 timestamps, and portable file-relative links.

## Architecture Flow

```mermaid
flowchart LR
    BUNDLE["OKF v0.3 Bundle Directory"] --> GATE["Containment Gate (realpath + commonpath + no dotfiles)"]
    GATE --> CLASS["6 File Classes (concept, non_concept, index, log, asset, hidden)"]
    CLASS --> CAP["Dual Byte Caps (1 MiB file, 64 KB frontmatter)"]
    CAP --> YAML["YAML12SafeLoader (No 1.1 Booleans, Aliases, Tags, Duplicate Keys)"]
    YAML --> NORM["Normalization (RFC 3339, Scalar Lists, x- Extensions)"]
    NORM --> LINKS["File-Relative Links + index.md + log.md Conformance"]
```

## Module Lessons

Every lesson pairs an intuition-first guide (`README.md`), a five-badge portable notebook (`demo.ipynb`), runnable CLI scripts (`demo.py` and `solution.py` supporting `--dry-run`), and a learner starter stub (`exercise.py`).

| Lesson | Topic | Core `okf_lab` APIs & Spec Rules | Learning Bridge |
| :--- | :--- | :--- | :--- |
| [01.1 — Why OKF & Corpus Taxonomy](./01.1_why_okf_and_corpus_taxonomy/README.md) | Plain Markdown vs. monolithic prompts; open `type` system; 5 first-class properties; non-goals; positioning vs. `AGENTS.md` and `SKILL.md` | `parse_okf_file`, `parse_okf_text`, `dump_okf_document`, `scan_bundle`, `validate_bundle` | [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) |
| [01.2 — Bundle Directory Layout & File Classification](./01.2_bundle_directory_layout_and_file_classification/README.md) | Root markers, reserved `index.md`/`log.md`, 6 file classes (`W120`), dot-segments, `os.path.commonpath` containment against `/bundle-evil` & escaping symlinks | `classify_bundle_file`, `ensure_within_bundle`, `is_hidden_path`, `path_to_concept_id`, `concept_id_to_path`, `PathSecurityError` | [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) |
| [01.3 — YAML 1.2 Frontmatter & RFC 3339 Rules](./01.3_yaml_1_2_frontmatter_and_rfc3339_rules/README.md) | YAML 1.2 Core Schema (`yes`/`no`/`on`/`off` preserved as strings), `1 MiB`/`64 KB` caps, duplicate-key & alias-bomb blocking, RFC 3339 validation, `x-` extensions | `YAML12SafeLoader`, `parse_okf_text`, `parse_rfc3339`, `normalize_frontmatter`, `OkfParseError` | [02 · Structured Outputs & Function Calling](../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb) |
| [01.4 — File-Relative Paths & Index/Log Conformance](./01.4_file_relative_paths_and_index_log_conformance/README.md) | v0.3 file-relative vs. leading-`/` bundle-root resolution, percent-decoding, no wikilinks, root vs. subdirectory `index.md` (`E201`), newest-first `log.md` (`E202`) | `resolve_okf_link`, `validate_bundle`, `regenerate_indexes`, `PathSecurityError` | [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md) |

## Quick Verification Commands

Run all Module 01 scripts completely offline from `workshops/open-knowledge-format/` (zero cloud credentials or billing required):

```bash
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.1_why_okf_and_corpus_taxonomy/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.2_bundle_directory_layout_and_file_classification/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.3_yaml_1_2_frontmatter_and_rfc3339_rules/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.4_file_relative_paths_and_index_log_conformance/demo.py --dry-run
```

## Companion Reference Hubs

- **Workshop Hub:** [Open Knowledge Format (OKF) v0.3 Workshop Overview](../README.md)
- **Textbook Lecture:** [Lecture 01 — Foundations & Spec Anatomy](../lectures/01_foundations_and_spec_anatomy.md)
- **Architecture Decision Record:** [ADR-01 — YAML 1.2 & Bundle Boundaries](../architectures/01_adr_yaml12_and_bundle_boundaries.md)
- **Operator Cheatsheet:** [Cheatsheet 01 — YAML 1.2 & Frontmatter Rules](../cheatsheets/01_yaml12_and_frontmatter_rules.md)
- **Synthetic Fixture Bundle:** [`data/bundles/acme_retail_v03/`](../data/bundles/acme_retail_v03/index.md)

## Official OKF v0.3 Documentation

| Guide | Purpose |
| :--- | :--- |
| [OKF Portal (`okf.md`)](https://okf.md/) | High-level overview and motivation for Open Knowledge Format |
| [OKF Specification (`okf.md/spec`)](https://okf.md/spec) | Normative specification summary for bundles, frontmatter, and properties |
| [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) | Full OKF v0.3 specification including conformance rules and deferred non-goals |
| [OKF Quickstart (`okf.md/quickstart`)](https://okf.md/quickstart) | Authoring your first minimal OKF bundle |
| [OKF FAQ (`okf.md/faq`)](https://okf.md/faq) | Positioning relative to `AGENTS.md`, `SKILL.md`, and ecosystem conventions |

## Next Module

Continue to [Module 02 — Provenance, Trust, Freshness & Lifecycle](../02_provenance_trust_freshness_and_lifecycle/README.md) to layer auditable provenance, `<scheme>:<id>` trust tiers, `stale_after` freshness, cycle-safe `superseded_by` forwarding, and lossless `v0.2` to `v0.3` migration onto the bundle foundation established here.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
