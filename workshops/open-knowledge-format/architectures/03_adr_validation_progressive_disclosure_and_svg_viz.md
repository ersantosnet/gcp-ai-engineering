# ADR-03 — Validation Tiers, Progressive Disclosure & Offline SVG Viewer

**Status:** Accepted · **Module:** [`03_validation_scanning_and_reference_bundles`](../03_validation_scanning_and_reference_bundles/README.md) · **Security Control:** `F-05`

## Context

Static knowledge corpora degrade quickly without automated CI gates, yet loading an entire multi-hundred-file bundle into an LLM context window wastes tokens and degrades recall. Additionally, upstream `reference_agent` renders `viz.html` with CDN-hosted Cytoscape.js and `marked`, introducing external supply-chain dependencies and XSS risks if untrusted concept titles, descriptions, or `javascript:` links are injected via `.innerHTML`.

## Decision

1. **Layered Deterministic Validation (`okf_lab/validator.py`):**
   - Separate conformance diagnostics cleanly into **Errors (`E*`)** (parse/cap failures, frontmatter on subdirectory `index.md` or `log.md`, invalid `log.md` date ordering, missing required fields on `generated`/`verified[]`/`sources[]`/`Attested Computation`, escaping links, or `superseded_by` cycles), **Warnings (`W*`)** (`W120` non-concept `.md`, `W130` broken relative link, `W140` `superseded_by` on non-deprecated concept, `W150` non-standard key hint), and **Info (`I*`)** (`I204` historical verification, `I205` stale concept, `I206` missing attester/computation block).
   - Default mode fails only on Errors (`strict=False`); `--strict` promotes warnings to CI failures. Map workshop rules cleanly to ecosystem linters `okflint` (`Core: F001–F002/R001–R002`, `Profile: F101–F106/S101–S102`, `Hygiene: L001–L003/S201/R201/F201`) and `okf-cli` (`35` `okf/*` + `26` `kc/*` rules).
2. **Progressive Disclosure & Soft-Budget Packing (`okf_lab/scanner.py`):**
   - Navigate bundles one directory level at a time via `index.md` (zero embedding latency), backed by a deterministic 7-flag CLI scanner (`--type`, `--tag`, `--grep`, `--current`, `--stale`, `--deprecated`, `--unverified`).
   - Pack selected concepts with greedy `pack_context_budget()` in `O(k log k + n)` time: always retain root `index.md`, then add concepts ordered by conflict precedence and graph hop distance until `context_budget` is reached.
3. **Zero-CDN Offline SVG Visualizer (`okf_lab/viewer.py`):**
   - Generate self-contained offline `viz.html` using inline SVG and vanilla JavaScript with zero external `<script>` or `<link>` CDN tags.
   - Embed a hardened deterministic SHA-256 hash CSP header (`STRICT_VIEWER_CSP`: `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-...'; style-src 'sha256-...'; img-src data:; base-uri 'none'; form-action 'none';">`, zero `'unsafe-inline'`).
   - Escape embedded graph JSON with `escape_json_for_html_script()` (`<` -> `\u003c`, `>` -> `\u003e`, `&` -> `\u0026`, `\u2028`, `\u2029`) to prevent `</script>` breakout.
   - Enforce `is_safe_viewer_href()` allowing only `https://` URLs and normalized in-bundle relative paths (explicitly rejecting `javascript:`, `data:`, `vbscript:`, `file:`, `http:`, protocol-relative `//`, and `..` escapes).
   - Construct DOM nodes exclusively via `document.createElementNS`, `document.createElement`, `textContent`, and `replaceChildren` (zero `.innerHTML`, `eval`, or native browser `alert()`/`confirm()`/`prompt()` dialogs).
   - Provide BFS blast-radius (`compute_blast_radius`) and orphan detection (`in_degree == 0` outside root `index.md`) over the static link graph.

## Consequences

- **Positive:** Eliminates third-party CDN dependencies, defeats stored XSS and script breakout from untrusted Markdown bundles, and guarantees deterministic `0`-latency bundle discovery.
- **Trade-off:** Inline SVG layout prioritizes clear topological inspection and blast-radius tracing for bundles of tens to hundreds of concepts rather than GPU-accelerated physics for massive multi-thousand-node graphs.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
