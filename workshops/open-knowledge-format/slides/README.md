# Marp Slide Decks (`slides/`)

Three presentation-ready [Marp](https://marp.app/) Markdown slide decks aligned with the 3-day full delivery (and adaptable to 1-day or 2-day executive workshops in [`INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)).

| Deck | Delivery Day | Modules | Core Topics |
| :--- | :---: | :---: | :--- |
| [01 — OKF v0.3 Specification, Trust & Migration](01_day1_okf_spec_and_trust.md) | Day 1 | `M01`–`M02` | Why OKF exists, `AGENTS.md`/`SKILL.md`/OKF triad, YAML 1.2 SafeLoader, dual `1 MiB`/`64 KB` caps, `W120`, 5 first-class properties, `team:` -> `machine-confirmed`, trivial-edit rule, `I204`, 4-level conflict precedence, and lossless `v0.2`↔`v0.3` migration |
| [02 — Validation, Attestation & Knowledge Catalog](02_day2_attestation_and_knowledge_catalog.md) | Day 2 | `M03`–`M05` | `validate.py`/`okflint`/`okf-cli`, progressive disclosure (`scan.py`), `acme_retail`/`ga4`/`crypto_bitcoin`/`stackoverflow` bundles, zero-CDN SVG `viz.html`, deterministic `O(n)` SQL attestation, GA Path A vs. Preview Path B, IAM traps, quotas, `metadataJobs`, and `15`-tool Remote MCP |
| [03 — Skills, ADK 2.15 Agents, Safety & Capstone](03_day3_skills_adk_safety_and_capstone.md) | Day 3 | `M06`–`M07` | Fresh Apache-2.0 skills (`okf-bundle-author`, `okf-trust-consumer`), `.well-known/okf` convention, `okf_enricher`, IP-pinned SSRF `web_fetcher.py`, Apache Ossie `0.1.1` (`hmac.compare_digest`), 4 separated ADK `2.15.0` packages, fail-closed 3-layer safety gate, 4-tier ablation, FinOps, and 100-pt anti-cheater capstone |

## Rendering Slides Locally

Open any deck with the **Marp for VS Code** extension for live side-by-side preview and PDF/HTML export, or render with a locally installed pinned `marp` CLI binary:

```bash
# Install a pinned local Marp CLI binary once (avoid unpinned npx)
npm install --save-dev --save-exact @marp-team/marp-cli@4.1.2
./node_modules/.bin/marp slides/01_day1_okf_spec_and_trust.md --html -o /tmp/okf_day1.html
```

## Navigation

- [Workshop Home](../README.md)
- [Textbook Lectures](../lectures/README.md)
- [Architecture Decision Records](../architectures/README.md)
- [Operator Cheatsheets](../cheatsheets/README.md)
- [Official Reference Catalog](../references/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
