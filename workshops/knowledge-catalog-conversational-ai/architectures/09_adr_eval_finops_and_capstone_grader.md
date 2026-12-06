# ADR-09 — 4-Tier Ablation, FinOps Telemetry & Anti-Cheater Capstone Grading

**Status:** Accepted · **Module:** `09_eval_finops_context_testing_and_capstone`

## Context

Qualitative demos ("the agent answered one prompt nicely") cannot prove Knowledge Catalog's engineering ROI, and simple capstone graders that only inspect return dictionaries are trivially defeated by hardcoded outputs, reversed safety pipelines, or mutating tool configs.

## Decision

1. **Paired Bootstrap 4-Tier Ablation (`eval_golden_20.jsonl`):** Benchmark `T0` (raw schema) -> `T1` (`+Glossary/Aspects`) -> `T2` (`+OKF v0.2 & DQ/Metadata Gate`) -> `T3` (`+Verified @param Data Agent`) across 20 prompts spanning 4 verticals and 4 PII/security traps using deterministic `paired_bootstrap_ci(..., seed=42)` so lift claims carry 95% confidence intervals. Provide `--limit N` and `--tier` flags to control live evaluation spend.
2. **FinOps Unit Economics (`pricing.py` & `pricing.json`):** Enforce a **90-day staleness warning** on dated price snapshots, attribute `DataScan` spend with `execution_identity`, bill `DATA_DOCUMENTATION` `thoughtsTokenCount` at the **output** token rate (`compute_billable_token_usage`), and filter charges via `ca-bq-job`, `data-agent-id`, and `goog-dataplex-workload-type: LINEAGE`.
3. **Deterministic 100-Point Anti-Cheater Grader (`09.3/.../grade.py`):** Verify five 20-point gates (`R1`–`R5`): compiled `Workflow` AST & `@functools.wraps` schema preservation, Layer 1 `0 B` blocks, cryptographic **`NonceDlpSpy`** causal ordering (`dlp_seq < ma_seq` with dynamic nonce propagation into Model Armor), read-only `DataAgentToolset` (`enable_data_agent_modification=False`) + 15-tool MCP allowlist, and `InMemoryRunner` + Studio `:8092` contract + `remaining_active == 0`.
4. **Isolated Companion Studio (`127.0.0.1:8092`):** Serve `/api/health` and `/health` (never `/healthz`), strict CSP, HTTP `422` allowlisted `gs://` URI validation, safe DOM `textContent` rendering, zero native browser popups, and strictly isolate `studio/preview_fixtures.py` from every lesson and agent package.

## Consequences

- **Positive:** Produces reproducible statistical evidence of context lift, prevents trivial grader spoofing, and verifies offline in seconds inside CI.
- **Trade-off:** A 20-prompt golden set gives wide bootstrap intervals for small effects (`~5–10 pp`); production teams should expand to `>= 100` domain prompts.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
