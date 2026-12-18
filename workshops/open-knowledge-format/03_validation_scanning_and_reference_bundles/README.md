# Module 03 — Validation, Scanning & Reference Bundles

Module 03 establishes the **deterministic quality, discovery, and visual audit layer** for Open Knowledge Format (OKF v0.3) bundles. Before an enterprise AI agent runs a SQL computation or publishes concepts into Google Cloud Knowledge Catalog, teams must enforce conformance in CI, retrieve only the right concepts under a tight token budget, capture domain warehouse quirks across real datasets, and inspect dependency impact without introducing external CDN or XSS risk.

**Workshop Hub:** [Open Knowledge Format (OKF v0.3) Workshop](../README.md) · **Lecture:** [Lecture 03](../lectures/03_validation_scanning_and_reference_bundles.md) · **ADR:** [ADR-03](../architectures/03_adr_validation_progressive_disclosure_and_svg_viz.md) · **Cheatsheet:** [Ecosystem, Security & FinOps](../cheatsheets/06_ecosystem_security_and_finops.md)

```mermaid
flowchart LR
    B["OKF v0.3 Bundle (acme_retail_v03 + snapshots)"] --> L1["03.1 Spec Validation & CI Gates (validate.py, okflint, okf-cli)"]
    L1 --> L2["03.2 Progressive Disclosure & 7-Flag Scanner (scan.py + budget)"]
    L2 --> L3["03.3 Real-World Bundles & BigQuery Sharding (demo.sql)"]
    L2 --> L4["03.4 Offline Zero-CDN SVG viz.html & Blast-Radius Analysis"]
    L3 --> M4["Module 04: Attested Computations & Runtime Verification"]
    L4 --> M4
```

## Module Learning Objectives

1. **Enforce deterministic CI conformance (`03.1`):** Run `okf_lab.validator.validate_bundle()` in default and `--strict` modes (`E*`, `W120`–`W150`, `I204`–`I206`) and map diagnostic tiers across `okflint`, `OKF-Schema`, and `okf-cli`.
2. **Navigate bundles with zero embedding latency (`03.2`):** Traverse `index.md` trees progressively, filter concepts with all `7` `okf_lab.scanner` flags, pack prompt context greedily via `pack_context_budget()`, and preview frontmatter-free subdirectory index regeneration.
3. **Dissect four production-grade reference bundles (`03.3`):** Contrast domain warehouse traps across `acme_retail` (4-component COGS), `ga4` (`_SHARD_SUFFIX_RE`, `_TABLE_SUFFIX`, `UNNEST(event_params)`), `crypto_bitcoin` (`1e8` Satoshis, `BIP-0030`), and `stackoverflow` (`2022-11-25` archive, pipe vs. angle-bracket tags).
4. **Audit dependency impact safely offline (`03.4`):** Generate a zero-CDN, CSP-hardened SVG viewer (`viz.html`, Control `F-05`) with script-breakout JSON escaping, strict URI allowlisting, orphan detection, and BFS blast-radius traversal.

## Lesson Directory

| Lesson | Core APIs & Artifacts | Key Fixtures & Outputs | Files |
| :--- | :--- | :--- | :--- |
| **[03.1 — Spec Validation & CI Gates](./03.1_spec_validation_and_ci_gates/README.md)** | `validate_bundle`, `ValidationReport`, `okflint` / `OKF-Schema` / `okf-cli` rule taxonomy | `data/bundles/acme_retail_v03/` (`W120`, `I204`, `I205`) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[03.2 — Progressive Disclosure & Bundle Scanning](./03.2_progressive_disclosure_and_bundle_scanning/README.md)** | `scan_bundle` (7 flags), `pack_context_budget`, `regenerate_indexes` | `data/bundles/acme_retail_v03/` + `index.md` hierarchy | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| **[03.3 — Dissecting Real-World Bundles & BigQuery Sharding](./03.3_dissecting_real_world_bundles_and_bigquery_sharding/README.md)** | `_SHARD_SUFFIX_RE`, `_TABLE_SUFFIX`, `UNNEST(event_params)`, `BIP-0030`, pipe tag splitting | `data/bundles/acme_retail_v03/`, `data/bundles/snapshots/{ga4,crypto_bitcoin,stackoverflow}/`, `demo.sql` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |
| **[03.4 — Static Graph Visualization & Impact Analysis](./03.4_static_graph_visualization_and_impact_analysis/README.md)** | `build_bundle_graph`, `compute_blast_radius`, `render_viz_html`, `escape_json_for_html_script`, `is_safe_viewer_href` | Ephemeral offline SVG `viz.html` (CSP + DOM-safe) | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |

## Quick Offline Verification Commands

Run every Module 03 demonstration offline (`--dry-run`, zero GCP charges, zero residual `viz.html` artifacts):

```bash
cd workshops/open-knowledge-format
uv run python 03_validation_scanning_and_reference_bundles/03.1_spec_validation_and_ci_gates/demo.py --dry-run
uv run python 03_validation_scanning_and_reference_bundles/03.2_progressive_disclosure_and_bundle_scanning/demo.py --dry-run
uv run python 03_validation_scanning_and_reference_bundles/03.3_dissecting_real_world_bundles_and_bigquery_sharding/demo.py --dry-run
uv run python 03_validation_scanning_and_reference_bundles/03.4_static_graph_visualization_and_impact_analysis/demo.py --dry-run
```

## Official Documentation Links

| Topic | Official Reference |
| :--- | :--- |
| OKF Validator Overview | [OKF Validator (`okf.md/validator`)](https://okf.md/validator) |
| OKF v0.3 Specification | [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| OKF Reference Bundles | [OKF Examples (`okf.md/examples`)](https://okf.md/examples) |
| OKF Tools & Linters | [OKF Tools (`okf.md/tools`)](https://okf.md/tools) |
| BigQuery Sharding Walker | [`src/reference_agent/sources/bigquery.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/bigquery.py) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
