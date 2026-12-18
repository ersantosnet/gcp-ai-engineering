# Lecture 03 — Validation Gates, Progressive Disclosure & Reference Bundles

**Module:** [03 — Validation, Scanning & Reference Bundles](../03_validation_scanning_and_reference_bundles/README.md) · **Companion Labs:** `03.1`–`03.4` · **ADR:** [ADR-03](../architectures/03_adr_validation_progressive_disclosure_and_svg_viz.md) · **Cheatsheet:** [06 — Ecosystem, Security & FinOps](../cheatsheets/06_ecosystem_security_and_finops.md) · **Estimated Study Time:** 60 minutes

An unvalidated knowledge bundle drifts within weeks: broken links accumulate, subdirectory `index.md` files accidentally gain frontmatter, and stale metrics remain indistinguishable from active ones. Equally dangerous is naive consumption — stuffing an entire bundle into an LLM context window wastes prompt tokens and dilutes attention. This chapter covers deterministic CI validation gates (`validate.py`, `okflint`, `okf-cli`, `OKF-Schema`), zero-latency progressive-disclosure scanning (`scan.py`), four real-world reference bundles (`acme_retail`, `ga4`, `crypto_bitcoin`, `stackoverflow`), and a zero-CDN, CSP-hardened offline SVG graph visualizer (`viz.html`) with blast-radius analysis.

## Learning Objectives

After studying this chapter and completing Lessons `03.1` through `03.4`, you will be able to:

1. Enforce deterministic OKF v0.3 CI gates using `okf_lab/validator.py` (`--json`, `--strict`) and map diagnostic severities to ecosystem linters (`okflint`, `okf-cli`, `OKF-Schema`).
2. Navigate bundles via level-by-level progressive disclosure, query concepts with all `7` `scanner.py` filter flags, and pack prompt windows greedily under a soft `context_budget`.
3. Dissect domain-specific warehouse traps documented in four reference bundles (`acme_retail` 4-component COGS, `ga4` `_SHARD_SUFFIX_RE` / `_TABLE_SUFFIX` / `UNNEST(event_params)`, `crypto_bitcoin` `1e8` Satoshi & `BIP-0030`, `stackoverflow` `2022-11-25` archive & tag delimiters).
4. Generate a zero-CDN, XSS-safe offline SVG graph viewer (`viz.html`, Control `F-05`) and compute BFS blast-radius and orphan-concept diagnostics.

## First-Principles Mental Model

Static knowledge differs fundamentally from ad-hoc web documents. For stable **"known knowns"** (schema quirks, KPI definitions, accounting policies), running dense vector embeddings on every query adds latency, drift, and unpredictable top-k cutoffs. OKF replaces guesswork with a **three-stage deterministic retrieval funnel**:

```mermaid
flowchart LR
    CI["CI Gate: validate.py + okflint + okf-cli"] --> IDX["Step 1: Read Root index.md (0 Embedding Latency)"]
    IDX --> HOP["Step 2: Hop Subdirectory index.md or Run scan.py (7 Flags)"]
    HOP --> PACK["Step 3: Greedy pack_context_budget (Precedence + Hop Distance)"]
    PACK --> VIZ["Audit & Impact: Offline SVG viz.html + BFS Blast Radius"]
```

## Deterministic Validation & Ecosystem Linters (`03.1`)

`okf_lab/validator.py` evaluates every file in a bundle and returns a structured `ValidationReport` separating fatal conformance **Errors (`E*`)**, advisory **Warnings (`W*`)**, and lifecycle **Info (`I*`)** findings:

| Severity | Codes | Meaning & Examples | Default (`strict=False`) | `--strict` |
| :---: | :--- | :--- | :---: | :---: |
| **Error** | `E100`–`E109`, `E201`, `E202`, `E210`–`E213`, `E220`, `E230` | YAML parse/cap/alias/duplicate-key errors; frontmatter on subdir `index.md` (`E201`) or `log.md` (`E202`) or misordered `log.md` dates; missing `generated.by` (`E210`), `verified[].by/at` (`E211`), invalid RFC 3339 (`E212`), missing `sources[].resource` (`E213`), `Attested Computation` missing `runtime` (`E220`), escaping link or `superseded_by` cycle (`E230`). | **Fail** (`ok=False`) | **Fail** (`ok=False`) |
| **Warning** | `W120`, `W130`, `W140`, `W150` | `W120` non-concept `.md` (`README.md`); `W130` broken relative link; `W140` `superseded_by` on non-deprecated concept; `W150` undefined non-standard key hint (`ttl`, `verified_at`, `replaced_by`). | Pass (`ok=True`) | **Fail** (`ok=False`) |
| **Info** | `I204`, `I205`, `I206` | `I204` historical verification (`verified[].at < generated.at`); `I205` stale concept (`now >= stale_after`); `I206` missing `attester` or computation block on `Attested Computation`. | Pass (`ok=True`) | Pass (`ok=True`) |

On our synthetic bundle `data/bundles/acme_retail_v03/`:
- `validate_bundle(acme_retail_v03, strict=False)` returns **`ok=True`** while surfacing `W120` (on `README.md`), `I204` (historical verification on `metrics/gross-margin-legacy.md`), and `I205` (stale `2025-01-01` on `metrics/gross-margin-legacy.md`).
- `validate_bundle(acme_retail_v03, strict=True)` returns **`ok=False`** because `W120` is promoted to a failure in strict CI mode.

### Mapping to Community Linters (`okflint`, `okf-cli`, `OKF-Schema`)

Teams adopting OKF across polyglot repositories layer specialized linters over core spec conformance:

- **`okflint` (Python 3.12+):** Enforces three tiers — **Core (§9)** (`F001`, `F002`, `R001`, `R002`, error -> exit `1`), **Profile** (`F101`–`F106`, `S101`–`S102`, user-defined org profile YAML, error -> exit `1`), and **Hygiene** (`L001`–`L003`, `S201`, `R201`, `F201`, warning -> exit `0`). Running `okflint audit` always exits `0` for reporting dashboards, while `okflint validate` acts as a blocking CI gate.
- **`okf-cli` (rierek, Go):** Enforces **`35` `okf/*`** spec rules (`34` mapped directly to `validate.py` codes plus `okf/bundle/version`) and **`26` `kc/*`** Knowledge Catalog governance rules via `okf check --strict` and `okf migrate`.
- **`OKF-Schema` (Python):** Validates per-`type` frontmatter shapes against team-authored JSON, YAML, or JSON5 schemas under `_schema/`.

## Progressive Disclosure & 7-Flag Bundle Scanning (`03.2`)

Rather than concatenating every `.md` file into a 100K-token prompt, an OKF consumer starts at root `index.md` (`title`, `description`, subdirectory map), descends only into relevant subdirectories, and filters deterministically with `okf_lab/scanner.py`:

```bash
python3 -m okf_lab.scanner data/bundles/acme_retail_v03 \
  --type "Attested Computation" --current --json --budget 4000
```

`scanner.py` implements all `7` canonical filter flags: `--type`, `--tag`, `--grep`, `--current` (excludes `deprecated` and `unknown` status), `--stale`, `--deprecated`, and `--unverified`, plus `--json` and `--budget`.

### Greedy Soft `context_budget` Packing (`O(k log k + n)`)

`pack_context_budget(bundle_root, entries, context_budget=4000)` solves prompt-budget packing deterministically:

1. Always reserves and includes root `index.md` first so the agent retains top-level bundle orientation.
2. Sorts candidate concepts in `O(k log k)` by 4-level OKF conflict precedence (`status` -> `trust_tier` -> freshness -> `generated.at`) and shallowest directory/graph hop depth.
3. Greedily appends concept bodies while `used_chars + entry.char_len <= context_budget`, returning `{"budget_chars", "used_chars", "included", "skipped"}` so callers know explicitly which concepts were truncated.

`regenerate_indexes()` refreshes directory `index.md` files deterministically — preserving bundle-root frontmatter (defaulting `okf_version: "0.3"`) while keeping every subdirectory `index.md` strictly frontmatter-free.

## Dissecting Real-World Reference Bundles (`03.3`)

Four upstream reference bundles (mirrored as synthetic snapshots under `data/bundles/` with runnable GoogleSQL in `03.3/demo.sql`) illustrate why real analytics teams encode domain quirks in OKF rather than trusting raw DDL:

| Reference Bundle | Core Warehouse Trap | How OKF Captures It |
| :--- | :--- | :--- |
| **`acme_retail`** | Full COGS requires **4 components**: `product_cost` (`acme.catalog.products`, inner `JOIN`) plus `fulfillment_cost`, `shipping_cost`, and `payment_fee` (`LEFT JOIN`s). Agents querying only `orders` + `products` inflate gross margin dramatically. | Documented in `metrics/gross-margin.md` and enforced via `computations/gross-margin-period.md` (`type: Attested Computation`). |
| **`ga4`** (`ga4_obfuscated_sample_ecommerce`) | Daily date-sharded tables (`events_20201101`, `events_20201102`, ...) explode schema lists; nested `event_params` arrays require `UNNEST(event_params)` or `CROSS JOIN T.event_params`. | `BigQuerySource` collapses sharded families via `_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")` into one `tables/events_.md` concept documenting `_TABLE_SUFFIX` and `UNNEST(event_params)`. |
| **`crypto_bitcoin`** | Raw output values are denominated in **Satoshis** (`1 BTC = 100,000,000 Satoshis`, requiring `/ 100000000.0`), and two historical blocks contain duplicate coinbase transaction hashes (**`BIP-0030`**). | `tables/outputs.md` documents the `1e8` divisor; `references/metrics/duplicate_transactions.md` warns against assuming `transactions.hash` is globally unique. |
| **`stackoverflow`** | Public dataset is a **static archive last updated `2022-11-25`**; `posts_questions.tags` separates tags with pipe `\|`, whereas `posts_tag_wiki_excerpt` and `stackoverflow_posts` use angle-bracket format (`<python><sql>`). | `datasets/stackoverflow.md` records the `2022-11-25` freeze date; `tables/posts_questions.md` documents the delimiter mismatch explicitly so SQL pipe-splitting never silently returns zero rows. |

## Zero-CDN Offline SVG Graph Viewer & Blast-Radius Analysis (`03.4`)

Upstream `src/reference_agent/viewer/generator.py` builds `viz.html` by loading Cytoscape.js and `marked` from public CDNs. In security-sensitive enterprise environments — or offline classrooms — external CDN scripts violate Content Security Policy and create stored XSS surfaces when rendering untrusted Markdown titles or links.

`okf_lab/viewer.py` (Control `F-05`) replaces CDN bundles with a **self-contained, zero-CDN offline SVG + vanilla JS generator**:

1. **Strict Hash-Based CSP Header (`STRICT_VIEWER_CSP`):** Embeds `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-...'; style-src 'sha256-...'; img-src data:; base-uri 'none'; form-action 'none';">` using deterministic SHA-256 hashes of the static viewer JS/CSS — zero `'unsafe-inline'` and zero external `<script src=...>` or `<link href=...>` tags.
2. **Script-Breakout Escaping (`escape_json_for_html_script`):** Escapes `<` (`\u003c`), `>` (`\u003e`), `&` (`\u0026`), `\u2028`, and `\u2029` inside the embedded JSON graph payload so a malicious concept title containing `</script><img onerror=...>` cannot break out of the data block.
3. **Strict URI Allowlist (`is_safe_viewer_href`):** Permits **only** `https://...` URLs and normalized in-bundle relative paths; explicitly blocks `javascript:`, `data:`, `vbscript:`, `file:`, `http:`, protocol-relative `//`, and `..` traversal.
4. **DOM-Safe Rendering & Zero Native Dialogs:** Builds every SVG element and tooltip via `document.createElementNS`, `document.createElement`, `textContent`, and `replaceChildren` — zero `.innerHTML`, zero `eval`, and zero `window.alert()`/`confirm()`/`prompt()`.

### Graph Impact & Orphan Diagnostics

`build_bundle_graph()` constructs a directed adjacency list from validated in-bundle links and detects **orphan concepts** (any concept with `in_degree == 0` outside root `index.md`). `compute_blast_radius(graph, target_concept_id)` runs bidirectional BFS to report:

- `upstream_dependencies`: concepts referenced by `target_concept_id`.
- `downstream_impacted`: concepts (metrics, policies, attested computations) that transitively depend on `target_concept_id`.
- `hop_distances`: shortest hop count to each impacted concept, giving stewards an exact checklist before modifying a foundational table like `tables/orders`.

## Self-Check Review Questions

1. **What distinguishes `okflint` Core rules from Hygiene rules in a CI pipeline?**
   <details><summary>Answer</summary>Core rules (`F001`–`F002`, `R001`–`R002`) and Profile rules (`F101`–`F106`, `S101`–`S102`) are errors that cause `okflint validate` to exit `1`, whereas Hygiene rules (`L001`–`L003`, `S201`, `R201`, `F201`) are advisory warnings that exit `0`.</details>
2. **Why does `_SHARD_SUFFIX_RE` match `\d{6,8}` at the end of BigQuery table names?**
   <details><summary>Answer</summary>BigQuery date-sharded tables append `YYYYMM` (`6` digits) or `YYYYMMDD` (`8` digits) suffixes (such as GA4 `events_20210131`). Collapsing them into one wildcard family (`events_`) prevents generating hundreds of duplicate concept files and prompts agents to filter with `_TABLE_SUFFIX`.</details>
3. **How does `escape_json_for_html_script()` prevent XSS when embedding concept metadata inside `viz.html`?**
   <details><summary>Answer</summary>HTML parsers scan for literal `</script>` inside `<script>` tags before the JavaScript parser runs. Replacing `<`, `>`, `&`, `\u2028`, and `\u2029` with Unicode escape sequences makes it impossible for untrusted concept text to close the script block prematurely.</details>

## Official References

- [OKF Validator Overview (`okf.md/validator`)](https://okf.md/validator)
- [OKF Reference Bundles & Examples (`okf.md/examples`)](https://okf.md/examples)
- [GA4 Reference Bundle (`bundles/ga4/tables/events_.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/tables/events_.md)
- [Crypto Bitcoin Reference Bundle (`bundles/crypto_bitcoin/tables/outputs.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/outputs.md)
- [StackOverflow Reference Bundle (`bundles/stackoverflow/tables/posts_questions.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_questions.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
