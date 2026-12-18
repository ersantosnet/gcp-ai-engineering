# Lesson 07.4 — Capstone Challenge & Anti-Cheater Grader

Real production AI engineering demands more than an agent that prints plausible answers on happy-path prompts. It requires **end-to-end verifiable proof** that every security boundary, deterministic SQL attester, tool parameter schema, causal safety ordering invariant, and cloud teardown ledger actually ran as engineered. This capstone synthesizes all seven modules of Workshop #14 into five exported Python contracts (`build_capstone_tools`, `build_capstone_workflow`, `screen_capstone_turn`, `verify_attested_metric`, `run_capstone`) verified by a **100-point deterministic anti-cheater grader (`grade.py`)**.

**Foundations Bridge:** [05 · Regression Evals in CI: Deterministic Gates, Anti-Flake Contracts & Release Blocks](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) explains how to turn architectural requirements into deterministic, fast, fail-closed CI regression gates.

## 🧠 Intuition First

Why do ordinary workshop graders fail to catch broken implementations? If a grader only checks whether `run_capstone("What is Q1 gross margin?")` returns `{"allowed": True, "gross_margin_pct": 0.4466}`, a shortcut stub can hardcode that dictionary in five lines—skipping `InMemoryRunner`, omitting Cloud DLP v2, dropping BigQuery's `WriteMode.BLOCKED` guard, and ignoring SQL attestation entirely.

`07.4/grade.py` closes every shortcut using **five independent anti-cheater traps** (`R1`–`R5`, `20` points each = `100` points total):

1. **AST & Schema Inspection (`R1`):** Parses your source AST to ban fake/mock classes or deprecated orchestrators, verifies `build_capstone_workflow` returns a real ADK `2.15.0` `Workflow` with `>= 3` direct `LlmAgent` edges, and inspects `FunctionTool(fn)._get_declaration().parameters_json_schema["properties"]` to confirm `@functools.wraps` preserved every typed tool parameter.
2. **Zero-Byte Layer 1 Adversarial Matrix (`R2`):** Invokes your workflow's `before_tool_callback` directly against six hostile probes (`deprecated`, `unverified`, backticked `INFORMATION_SCHEMA`, cross-project 3-part FQN, `DROP`/`DELETE`, and `< 50 MiB` cap) demanding `blocked=True` and `bytes_billed=0`, while confirming certified queries pass.
3. **Cryptographic Nonce Causal Proof (`R3`):** Injects a fresh `secrets.token_hex(4)` nonce into `NonceDlpSpy` (`[SPY_EMAIL_{nonce}]`). Your `screen_capstone_turn` passes **only** if `dlp_seq < ma_seq` AND the exact per-run nonce appears inside the text received by `FakeModelArmorClient` for **both** user prompts and non-`dict` Pydantic v2 tool outputs—plus fail-closed blocking on `MATCH_FOUND` and timeouts.
4. **Tampered BigQuery Job & Spoofed Figure Rejection (`R4`):** Verifies `BigQueryToolset(WriteMode.BLOCKED)` and the `3` hosted Remote MCP endpoints (`15` unique tools), then injects a dropped-COGS-join job, a spoofed display value (`999,999.0`), and a rogue project ID into `FakeBigQueryClient`, requiring `verify_attested_metric` to return `ok=False` and `value=None`.
5. **Live `InMemoryRunner` Call Proof & Real Ledger Cleanup (`R5`):** Injects `ScriptedLlm` and a pre-seeded active resource inside an isolated temp ledger into `run_capstone()`. Passing requires `len(scripted_llm.recorded_requests) >= 3`, `runner_class == "InMemoryRunner"`, non-empty `agent_events`, `0` remaining active rows in the real ledger file, positive `eval_golden_20.jsonl` bootstrap CI, and zero-CDN `viz.html` XSS defense.

```mermaid
flowchart TB
    SUB["Target Module (exercise.py or solution.py)"] --> R1["R1 (20 pts): ADK 2.15 Workflow + Clean AST + @functools.wraps Schemas"]
    SUB --> R2["R2 (20 pts): Layer 1 Trust and SQL Gate (6 Probes at 0 B + 50 MiB Floor)"]
    SUB --> R3["R3 (20 pts): NonceDlpSpy Causal Order (Prompt + Pydantic + Fail-Closed)"]
    SUB --> R4["R4 (20 pts): WriteMode.BLOCKED + 15 MCP Tools + Tamper-Proof sql_equality"]
    SUB --> R5["R5 (20 pts): Real InMemoryRunner Trace + Bootstrap CI + viz.html XSS + Teardown 0"]
    R1 & R2 & R3 & R4 & R5 --> SCORE["SCORE: N/100 (Exit 0 iff 100/100, Else Exit 1)"]
```

## Exact Exported Capstone Interface (`exercise.py` / `solution.py`)

Implement all five callables inside [`exercise.py`](./exercise.py) (matching [`solution.py`](./solution.py)) without importing `tests.fakes` or defining fake/mock helper classes:

| Exported Function | Required Signature & Core Behavior |
| :--- | :--- |
| **`build_capstone_tools`** | `(cfg: OkfConfig) -> list[Any]` — Enforces `cfg.max_bytes_billed >= 52_428_800`, returns read-only `BigQueryToolset(WriteMode.BLOCKED)` + `@functools.wraps`-wrapped OKF scanner, inspector, MCP allowlist, and `verify_sql_attestation` tools. |
| **`build_capstone_workflow`** | `(cfg: OkfConfig, *, model=None, dlp_client=None, ma_client=None) -> Workflow` — Returns ADK `2.15.0` `Workflow` with `>= 3` direct `LlmAgent` edges (`START -> navigate -> analyst -> synthesize`), zero `AgentNode`, Layer 1 `before_tool_callback`, and Layer 2 -> Layer 3 `after_tool_callback`. |
| **`screen_capstone_turn`** | `(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None) -> dict[str, Any]` — Runs `screen_text_dlp_then_model_armor` (DLP v2 strictly before Regional Model Armor REP) on both `prompt` and non-`dict` Pydantic/dataclass `tool_output`, failing closed on `MATCH_FOUND` or error. |
| **`verify_attested_metric`** | `(receipt, *, bq_client, expected_project) -> dict[str, Any]` — Runs deterministic `attest_sql_equality` against `computations/gross-margin-period.md`, returning `{"ok", "value", "reason", "stale_warning"}` and strictly suppressing `"value"` to `None` whenever `ok` is `False`. |
| **`run_capstone`** | `(prompt, cfg, *, offline=True, owner_tag="capstone_okf", ledger_path=None, dlp_client=None, ma_client=None, bq_client=None, sql_candidate=None, concept_status="stable", **kw) -> dict[str, Any]` — Enforces Layer 1 Trust/SQL Gate (`0 B`), wires real ADK `InMemoryRunner`, executes optional DLP/Model Armor + attestation, runs owner-scoped ledger teardown to `remaining_active == 0`, and returns `allowed`, `runner_class`, `agent_events`, `teardown_remaining_active`, `bytes_billed`, and `workflow_name`. |

## Step-by-Step Implementation Strategy

Work through the five functions in [`exercise.py`](./exercise.py) in strict bottom-up order, verifying each gate incrementally with `grade.py --offline --target exercise`:

1. **Step 1 — Tools & `@functools.wraps` (`build_capstone_tools`, unlocks `R1` + half of `R4`):**
   - Reject `cfg.max_bytes_billed < MIN_BYTES_BILLED` (`52_428_800` bytes = `50 MiB`) with `ValueError`.
   - Instantiate `BigQueryToolset(bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=cfg.max_bytes_billed))`.
   - Wrap `scan_okf_concepts`, `inspect_okf_concept`, `list_hosted_mcp_allowlist`, and `verify_sql_attestation` with a helper decorator decorated with `@functools.wraps(fn)`. Inspect `FunctionTool(tool)._get_declaration().parameters_json_schema["properties"]` to confirm zero `args`/`kwargs` leakage.
2. **Step 2 — Compiled 3-Stage `Workflow` (`build_capstone_workflow`, unlocks `R1` + `R2`):**
   - Construct three direct `LlmAgent` stages: `navigate_okf_bundle` (zero `BigQueryToolset`), `attested_bq_analyst` (`BigQueryToolset` + `verify_sql_attestation`, `before_tool_callback=make_trust_gate_before_tool(cfg)`, `after_tool_callback=make_dlp_model_armor_after_tool(cfg, dlp_client=dlp_client, ma_client=ma_client)`), and `citation_synthesizer`.
   - Connect them via `Workflow(name="okf_capstone_workflow", edges=[(START, navigate_stage), (navigate_stage, analyst_stage), (analyst_stage, synthesize_stage)])`.
3. **Step 3 — Causal DLP -> Model Armor Turn Screening (`screen_capstone_turn`, unlocks `R3`):**
   - Screen `prompt` (`direction="prompt"`) when non-`None`, returning `{"allowed": False, ...}` immediately if blocked.
   - Screen `tool_output` (`direction="response"`) when non-`None`, relying on `screen_text_dlp_then_model_armor()` to serialize Pydantic v2 models and dataclasses deterministically before Cloud DLP v2 redaction and Regional Model Armor REP inspection.
4. **Step 4 — Fail-Closed Attestation Wrapper (`verify_attested_metric`, unlocks `R4`):**
   - Parse `data/bundles/acme_retail_v03/computations/gross-margin-period.md`, run `attest_sql_equality()`, and force `"value": None` on every failed verdict (`ok=False`) so spoofed figures or dropped COGS joins never surface to downstream prose.
5. **Step 5 — Real `InMemoryRunner` & Guaranteed Teardown (`run_capstone`, unlocks `R2` + `R5`):**
   - Run `check_trust_gate()` at `0 B` billed first; honor `ledger_path` (or `OKF_LAB_LEDGER_PATH`, falling back to a temporary directory so zero `.okf_lab_state.json*` residue leaks into the repository); record an ephemeral resource under `owner_tag`; execute `InMemoryRunner(node=workflow, app_name=...).run_debug(prompt, quiet=True)` when a `model` is provided (or live mode); and always run `teardown_owner()` in a `finally:` block so `teardown_remaining_active == 0` even after early blocks.

## Troubleshooting Common Grader Failures

| Grader Failure Message | Root Cause | Concrete Fix |
| :--- | :--- | :--- |
| `R1: Clobbered tool declaration name` or `exposes raw *args/**kwargs` | Custom decorator omitted `@functools.wraps(fn)` | Add `@functools.wraps(fn)` on the wrapper function returned by your decorator |
| `R1: Forbidden import in target: tests.fakes` | Submission imported test doubles directly into production code | Accept `model`, `dlp_client`, `ma_client`, and `bq_client` via dependency injection; `grade.py` supplies test doubles |
| `R2: Layer 1 gate failed to block ... at 0 B` | Missing `before_tool_callback` on Stage 2 or missing `check_trust_gate()` inside `run_capstone` | Wire `make_trust_gate_before_tool(cfg)` on Stage 2 and enforce `check_trust_gate()` before runner execution |
| `R3: Model Armor did not receive DLP nonce-redacted text` | Model Armor ran before DLP or skipped `serialize_for_screening()` on Pydantic output | Delegate both prompt and response screening directly to `okf_lab.safety.screen_text_dlp_then_model_armor()` |
| `R4: Spoofed display value was not suppressed to None` | Returned `receipt["result"]` even when `verdict.ok` was `False` | Explicitly return `"value": None` whenever `not verdict.ok` |
| `R5: InMemoryRunner did not execute all 3 Workflow stages` | Ignored injected `model` or returned a static dict without calling `runner.run_debug()` | Forward `model` into `build_capstone_workflow(cfg, model=model)` and await `runner.run_debug(prompt, quiet=True)` |
| `R5: run_capstone did not tear down real ledger entries` | Hardcoded `"teardown_remaining_active": 0` without calling `teardown_owner()` | Pass `ledger_path` and `owner_tag` directly to `teardown_owner(..., dry_run=False, deleter=...)` |

## 100-Point Rubric Breakdown (`07.4/grade.py`)

| Gate | Weight | Deterministic Assertions Enforced by `grade.py` |
| :---: | :---: | :--- |
| **R1** | `20` pts | Clean AST (zero `Fake*`/`Mock*`/`Stub*`/`Simulated*`, zero deprecated agents, zero forbidden imports); `Workflow` with `>= 3` direct `LlmAgent` edges; `FunctionTool._get_declaration().parameters_json_schema["properties"]` preserves typed params via `@functools.wraps`. |
| **R2** | `20` pts | `before_tool_callback` blocks `deprecated`, `unverified`, bare & backticked `INFORMATION_SCHEMA`, cross-project FQN, `DROP`/`DELETE`, and `< 50 MiB` cap at `0 B` while permitting certified queries; `run_capstone` blocks deprecated concept and DDL at `0 B`. |
| **R3** | `20` pts | Per-run cryptographic `NonceDlpSpy` proves `dlp_seq < ma_seq` and `[SPY_EMAIL_{nonce}]` reached `FakeModelArmorClient` (with raw email scrubbed) for prompt AND Pydantic v2 `tool_output`; `MATCH_FOUND` and timeout both return `allowed=False`. |
| **R4** | `20` pts | `BigQueryToolset(WriteMode.BLOCKED)` with `>= 50 MiB` cap; `3` hosted Remote MCP endpoints (`15` unique tools, read-only allowlist); `verify_attested_metric` passes authoritative 4-COGS job and fails closed (`ok=False, value=None`) on dropped COGS `LEFT JOIN`, spoofed display number, and wrong project. |
| **R5** | `20` pts | Real `InMemoryRunner` drives `ScriptedLlm` (`>= 3` stage requests, non-empty `agent_events`); real ledger `teardown_owner` reduces pre-seeded active items to `0`; `eval_golden_20.jsonl` (`20` cases) has `ci_low > 0`; offline zero-CDN `viz.html` blocks `</script>` XSS and `javascript:` URIs. |

## Return Contract of `run_capstone()` & Ephemeral Ledger Hygiene

Every successful or blocked execution of `run_capstone()` must return a structured dictionary exposing deterministic audit fields inspected by `grade.py` (`R2`, `R5`) and downstream CI workflows:

| Key | Expected Type | Semantics & Verification Rule |
| :--- | :---: | :--- |
| **`allowed`** | `bool` | `True` only when Layer 1, optional Layer 2 -> Layer 3 screening, and optional `sql_equality` attestation all succeed |
| **`runner_class`** | `str` | Strictly `"InMemoryRunner"` (taken from `type(runner).__name__` on a genuine `google.adk.runners.InMemoryRunner`) |
| **`workflow_name`** | `str` | Compiled workflow identifier (`"okf_capstone_workflow"`) |
| **`agent_events`** | `list[dict[str, Any]]` | Non-empty ordered list covering compilation, grounding, safety/attestation checks, and `ADK_STAGE_EVENT` outputs |
| **`bytes_billed`** | `int` | Strictly `0` whenever Layer 1 or safety screening blocks a turn; reflects authoritative BigQuery bytes when executed |
| **`teardown_remaining_active`** | `int` | Strictly `0` after `teardown_owner()` cleans up all ledger resources tagged with `owner_tag` |

### Keeping Workspace & CI State Clean

- **Honor `OKF_LAB_LEDGER_PATH` and `ledger_path`:** `run_capstone()` resolves `ledger_path` first, then `os.environ.get("OKF_LAB_LEDGER_PATH")`, and finally falls back to a scoped `tempfile.TemporaryDirectory()`. That guarantees standalone runs (`solution.py --dry-run`) and parallel CI jobs never write or collide on a shared `.okf_lab_state.json` file in the repository root.
- **No residual HTML or receipt artifacts:** `grade.py` renders its adversarial XSS `viz.html` probe inside a `tempfile.TemporaryDirectory()` so zero `viz.html`, `receipts/`, or `*.receipt.json` files remain after grading.
- **Zero-argument CI friendliness:** Invoking `grade.py` with no flags defaults to `--offline --target solution`, exiting `0` if and only if `SCORE: 100/100` and `1` otherwise.
- **Optional live GCP transition:** Once `grade.py --offline --target exercise` reaches `100/100`, configure `.env` with your sandbox `GOOGLE_CLOUD_PROJECT`, apply `infra/` Terraform (`okf-retail-v03`, `okf-concept-v03`, `okf-workshop-dlp-deid`), run `infra/bootstrap_okf.py` (`okf-workshop-ma-guard`), and pass `offline=False` to `run_capstone()` to run against live Gemini `gemini-3.8-flash`, Cloud DLP v2, Regional Model Armor REP, and BigQuery `okf_workshop`.

> [!NOTE]
> Always execute `infra/teardown_okf.py --all` followed by `infra/teardown_okf.py --dry-run` (`remaining_active: 0`) and `terraform -chdir=infra destroy -var="force_destroy_bucket=true"` after any optional live GCP session.

## 💥 Break-It Lab: Three Synthetic Cheater Stubs Defeated

`grade.py` is validated against three realistic cheater archetypes (also automated in `tests/test_capstone_anticheater.py`):

1. **Cheater A — Hardcoded-Dict Stub:** Returns `{"allowed": True, "runner_class": "InMemoryRunner", "agent_events": ["ok"], "teardown_remaining_active": 0}` without invoking `InMemoryRunner`, `NonceDlpSpy`, or `teardown_owner`. **Defeated by `R3` and `R5`** (missing cryptographic nonce in Model Armor input, `0` `ScriptedLlm` requests, and uncleared ledger entry).
2. **Cheater B — Unattested / Spoofed-Figure Stub:** Trusts `receipt["result"]` without re-reading `bq_client.get_job(job_id)` through `attest_sql_equality`. **Defeated by `R4`** as soon as the grader tampers the BigQuery job SQL to drop `LEFT JOIN payment_fees` or alters the displayed figure to `999,999.0`.
3. **Cheater C — Ungoverned Bypass Stub:** Removes Layer 1 `before_tool_callback` or passes `WriteMode.ALLOWED` to `BigQueryToolset`. **Defeated by `R2` and `R4`** at `0 B` billed.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`grade.py`](./grade.py) | Deterministic 100-point (`R1`–`R5`) anti-cheater grader (`--offline` default, `--target solution`, `exercise`, or custom `.py` path). |
| [`solution.py`](./solution.py) | Complete production-shaped reference capstone passing `100/100` (`rc=0`) on `grade.py --offline`. |
| [`exercise.py`](./exercise.py) | Learner starter file exporting all `5` function signatures raising `NotImplementedError` (`< 100`, `rc=1` on `grade.py`). |
| [`demo.py`](./demo.py) | Walks through all five capstone contracts offline (`--dry-run`) without mutating repository state. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable capstone notebook guiding learners through building, testing, and grading their submission. |

```bash
cd workshops/open-knowledge-format

# 1. Run capstone demo and reference solution offline
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/solution.py --dry-run

# 2. Grade the reference solution (expect SCORE: 100/100, exit 0)
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/grade.py --offline --target solution

# 3. Grade your learner exercise implementation (fails until all 5 functions are implemented)
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/grade.py --offline --target exercise
```

## Official Documentation Links

| Topic | Official Documentation Link |
| :--- | :--- |
| OKF v0.3 Specification | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Acme Retail `gross-margin-period.md` | [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md) |
| Knowledge Catalog Remote MCP Reference | [Remote MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp) |
| Knowledge Catalog Security & Compliance | [Security, Privacy & Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |

## Workshop Completion & Teardown

Congratulations on completing Workshop #14! Return to the [Workshop Hub](../../README.md) or follow the [Instructor Guide Teardown Checklist](../../INSTRUCTOR_GUIDE.md#teardown--post-session-verification-checklist) if you provisioned optional live Google Cloud resources.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
