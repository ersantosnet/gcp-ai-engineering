# Cheatsheet 06 — Ecosystem Linters, SSRF/Safety Gates, ADK 2.15 & FinOps

## OKF Validator & Linter Rule Reference

| Tool | Rule Tiers / Scope | CI Behavior |
| :--- | :--- | :--- |
| `okf_lab/validator.py` (`validate.py`) | Errors `E100`–`E230`; Warnings `W120` (non-concept), `W130` (broken link), `W140` (`superseded_by` on non-deprecated), `W150` (non-standard key); Info `I204` (historical verification), `I205` (stale), `I206` (incomplete attestation) | Default fails on `E*`; `--strict` fails on `E*` + `W*`; `--json` outputs machine-readable report |
| `okflint` | **Core (§9):** `F001`–`F002`, `R001`–`R002` · **Profile:** `F101`–`F106`, `S101`–`S102` · **Hygiene:** `L001`–`L003`, `S201`, `R201`, `F201` | Core & Profile exit `1`; Hygiene exits `0`; `audit` always exits `0` |
| `okf-cli` (rierek) | **`35` `okf/*`** spec rules (`34` mapped to `validate.py` + `okf/bundle/version`) + **`26` `kc/*`** catalog rules | `okf check --strict` and `okf migrate` |
| `OKF-Schema` | Per-`type` frontmatter validation against `_schema/` JSON/YAML/JSON5 schemas | Enforces domain-specific concept templates |
| `perishables` | Deterministic `--as-of` trust, freshness, and sandboxed Attested Computation auditor | Verifies time-dependent staleness & attestation deterministically |
| `okf_lab/scanner.py` (`scan.py`) | `7` CLI flags: `--type`, `--tag`, `--grep`, `--current`, `--stale`, `--deprecated`, `--unverified` + `--json`, `--budget` | Zero-latency progressive disclosure + greedy `context_budget` packing |

## Security Controls Quick Check (`web_fetcher.py`, `viewer.py`, `safety.py`, Ossie)

| Module | Control | Exact Check |
| :--- | :--- | :--- |
| `web_fetcher.py` (`F-02`) | IP-pinned SSRF defense | `https://` only; `ip.is_global` blocking private, loopback, link-local (`169.254.169.254`), CGNAT `100.64.0.0/10`, unwrapped IPv6 `::ffff:`/`sixtofour`/`teredo`; connects to pinned IP with `Host` + `sni_hostname`; `follow_redirects=False` (`<= 3` hops); `5s`/`10s` timeouts; `40 KB` `iter_bytes()` cap |
| `viewer.py` (`F-05`) | Offline SVG `viz.html` | Zero external CDNs; strict CSP `<meta>`; `\u003c`/`\u003e`/`\u0026`/`\u2028`/`\u2029` JSON escaping; `https://` + in-bundle relative URI allowlist; `createElementNS`/`textContent` only; zero `alert()`/`confirm()`/`prompt()` |
| `attestation.py` (`F-06`) | Apache Ossie `0.1.1` pairing | Stage 1 (`semantic_model`, `semantic_model_version: "sha256:..."`) + Stage 2 (`metric`, `dimensions`, `default_time_dimension`) verified strictly with `hmac.compare_digest` |
| `safety.py` (`F-04`) | Fail-closed 3-layer gate | Spotlighting delimiters -> **Layer 1 Trust/SQL Gate (`0 B`)** -> **Layer 2 Cloud DLP v2 (`okf-workshop-dlp-deid`)** -> **Layer 3 Regional Model Armor REP (`modelarmor.us-central1.rep.googleapis.com`, `okf-workshop-ma-guard`)**; serializes non-`dict` payloads; blocks on error/timeout/`MATCH_FOUND` |

## Four Separated ADK `2.15.0` Agent Packages (`adk_agents/`)

| Package | ADK Pattern & Key Imports | Privilege Boundary |
| :--- | :--- | :--- |
| `bundle_navigator` | `LlmAgent` (`gemini-3.8-flash`) | Read-only bundle scan + hosted MCP allowlist; **zero BigQuery execution privilege** |
| `attested_analyst` | `BigQueryToolset(WriteMode.BLOCKED)` from `google.adk.integrations.bigquery.config` | Parameterized BigQuery read + `sql_equality` attester + `before_tool_callback` (Layer 1) + `after_tool_callback` (DLP -> Model Armor) |
| `okf_enricher` | `LlmAgent` + `gemini-3.5-flash-lite` summary helper | Defaults to `dry_run=True`; non-shrinkage guard (`# Schema`, `sources`); never fabricates `verified` |
| `okf_capstone_workflow` | `Workflow, START` from `google.adk.workflow` (**direct `LlmAgent` edges, zero `AgentNode`**) | `START -> navigate_stage -> analyst_stage -> synthesize_stage`; zero deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent` |

## Active Models & Workshop FinOps Table (`okf_lab/pricing.json`, `90`-Day Staleness Guard)

| Resource / Model | Endpoint / Scope | Reference Unit Price (USD) | Notes |
| :--- | :---: | :--- | :--- |
| `gemini-3.8-flash` | `global` | `$0.30` / 1M input · `$2.50` / 1M output | Default workshop model; `thoughts_billed_as: output` |
| `gemini-3.5-flash-lite` | `global` | `$0.10` / 1M input · `$0.40` / 1M output | Used for one-sentence `index.md` synthesis |
| `gemini-4-argon` | `global` | `$1.25` / 1M input · `$10.00` / 1M output | Complex reasoning / synthesis escalations |
| `gemini-embedding-2` | `global` | `$0.025` / 1M input · `$0.00` output | Embedding reference rate |
| BigQuery on-demand | `US` | `$6.25` / TiB | `10 MiB`/table min bill; workshop floor `50 MiB` (`52_428_800` B) |
| Dataplex compute | `us-central1` | `$0.089` / DCU-hr | Used by profiling / Auto DQ / `DATA_DOCUMENTATION` scans |
| Cloud DLP v2 / Model Armor | `us-central1` | `$1.00` / GB inspect · `$0.10` / 1M tokens | Co-located regional safety plane |
| `okf-pga-vpc` / Cloud NAT | `10.44.0.0/24` | `$0/month` idle · `~$0.044/hr` opt-in NAT | `enable_network_pga = false` by default; `$0` after `terraform destroy` |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
