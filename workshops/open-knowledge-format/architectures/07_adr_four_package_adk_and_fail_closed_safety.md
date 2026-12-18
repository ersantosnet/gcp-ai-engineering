# ADR-07 — Four Separated ADK 2.15 Packages & Fail-Closed 3-Layer Safety

**Status:** Accepted · **Module:** [`07_security_evaluation_and_capstone`](../07_security_evaluation_and_capstone/README.md) · **Security Control:** `F-04`

## Context

Combining read-only bundle exploration, BigQuery SQL execution, and bundle file writes inside a single monolithic agent violates least privilege (OWASP ASI02): an indirect prompt injection hidden inside an external OKF Markdown document or fetched web page could escalate a navigation turn into unauthorized SQL execution or bundle tampering. Furthermore, ADK `2.15.0` deprecates `SequentialAgent`/`ParallelAgent`/`LoopAgent` in favor of `Workflow`, requires identifier-safe Python package directories, and needs deterministic anti-cheater evaluation to prove safety gates actually ran in the correct causal order.

## Decision

1. **Four Separated Identifier-Safe ADK `2.15.0` Packages (`adk_agents/`):**
   - `adk_agents/bundle_navigator/`: Strictly read-only OKF bundle & hosted MCP allowlist explorer (**zero BigQuery execution tools or write privileges**).
   - `adk_agents/attested_analyst/`: Read-only parameterized BigQuery analyst using `google.adk.integrations.bigquery.BigQueryToolset` with `BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=DEFAULT_MAX_BYTES_BILLED)` plus deterministic `verify_sql_attestation`, `before_tool_callback` (Layer 1), and `after_tool_callback` (Layers 2 -> 3).
   - `adk_agents/okf_enricher/`: OKF v0.3 authoring agent with `dry_run=True` default writes, non-shrinkage guard (`# Schema` / `sources`), and zero fabricated `verified` entries.
   - `adk_agents/okf_capstone_workflow/`: Compiled `google.adk.workflow.Workflow` with **direct `LlmAgent` edges** (`[(START, navigate_stage), (navigate_stage, analyst_stage), (analyst_stage, synthesize_stage)]`, zero `AgentNode`, zero deprecated loop/sequential wrappers).
   - All packages load `data/bundles/` lazily at tool-call time (never at import time) and default to `gemini-3.8-flash`.
2. **Fail-Closed 3-Layer Safety Pipeline (`okf_lab/safety.py`):**
   - **Spotlighting:** Wrap untrusted Markdown, YAML, and web payloads in `<<<OKF_UNTRUSTED_CONTENT>>>` / `<<<END_OKF_UNTRUSTED_CONTENT>>>` delimiters, neutralizing embedded delimiter tags.
   - **Layer 1 — Trust & SQL Gate (`0 B` billed):** Block `deprecated`/`unknown` concepts, `unverified` concepts (unless explicitly opted in), unattested computation claims, DML/DDL SQL, `INFORMATION_SCHEMA` (bare or backticked), and unauthorized 3-part cross-project FQNs before any BigQuery slot or model call.
   - **Layer 2 — Cloud DLP v2 (`okf-workshop-dlp-deid`):** Run strictly *before* Layer 3 over deterministically serialized prompts and non-`dict` payloads (Pydantic v2 models, dataclasses, lists, sets via `serialize_for_screening()`).
   - **Layer 3 — Regional Model Armor REP (`modelarmor.{region}.rep.googleapis.com`):** Screen redacted prompts and model/tool responses (`okf-workshop-ma-guard`), failing closed (`allowed=False`) on `MATCH_FOUND`, `FAILURE`/`PARTIAL` invocation status, missing `sanitization_result`, timeout, or client exception.
   - Provision Cloud DLP v2 in Terraform (`infra/main.tf`) and Regional Model Armor via Python SDK (`infra/bootstrap_okf.py`) tracked in `.okf_lab_state.json`.
3. **Paired Ablation & Anti-Cheater Capstone Grader (`07.2` & `07.4/grade.py`):**
   - Measure 4-tier ablation (`T0`–`T3`) over `data/eval_golden_20.jsonl` (`accuracy`, `unattested_claim_rate`, `stale_citation_rate`, `avg_prompt_tokens`, `paired_bootstrap_ci`, and `okf_lab/pricing.json` with `90`-day staleness guard).
   - Grade `07.4/solution.py` with `5` deterministic 20-pt gates (`100` pts total): real ADK `Workflow` + `@functools.wraps` schema preservation, Layer 1 `0 B` blocks, cryptographic `NonceDlpSpy` causal ordering (`dlp_seq < ma_seq` and nonce propagation into Model Armor for prompts and non-`dict` tool outputs), `BigQueryToolset(WriteMode.BLOCKED)` + `sql_equality` attestation, and real `InMemoryRunner` execution + `viz.html` XSS check + owner-scoped teardown (`remaining_active == 0`).

## Consequences

- **Positive:** Enforces strict privilege separation across read/query/write agents, guarantees PII is redacted before prompt-injection screening, prevents fail-open degradation on API errors, and catches stubbed or ungoverned capstone submissions deterministically.
- **Trade-off:** Running Layer 2 DLP v2 and Layer 3 Model Armor sequentially adds two regional RPC round trips per turn, mitigated by zero-byte Layer 1 early rejection and regional co-location in `us-central1`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
