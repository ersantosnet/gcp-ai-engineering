# 09.3 — Capstone: Governed Conversational Intelligence Platform

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Agent & Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb)

Every concept across Modules 01 through 09 converges here in one runnable, graded **Governed Conversational Intelligence Platform**. You assemble the compiled **Google ADK `2.15.0` `Workflow`** wrapping [`adk_agents/capstone_workflow/`](../../adk_agents/capstone_workflow/agent.py), bind strictly read-only **`DataAgentToolset`** and **`BigQueryToolset`** integrations alongside the **3-endpoint Hosted Remote MCP allowlist (`15` unique tools)** and **OKF `v0.2` Context Set**, protect every turn with **Layer 1 Metadata Gate (`0 B`) → Layer 2 Cloud DLP v2 → Layer 3 Regional Model Armor REP**, execute through **`InMemoryRunner`**, inspect the live or offline **5-tab Showcase Studio (`127.0.0.1:8092`)**, verify deterministic owner-scoped teardown (`remaining_active == 0`), and pass the **100-point (`R1`–`R5 × 20`) anti-cheater grader (`grade.py`)**.

## 🧠 Intuition First

A real enterprise analytics platform fails at the **seams** between teams, not inside isolated single-feature demos:

- A data governance team defines `RESTRICTED_PII` aspects and OKF `v0.2` trust signals, yet an analyst agent connects with `enable_data_agent_modification=True` or forgets a `before_tool_callback`.
- A platform engineer wraps a Python tool function with a logging decorator (`def wrapper(*args, **kwargs):`) and forgets **`@functools.wraps(fn)`**—silently destroying the ADK `FunctionTool` JSON schema (`decl.name` becomes `"wrapper"` and typed parameters vanish into `args`/`kwargs`), causing Gemini tool calling to misfire in production.
- A security engineer calls Model Armor *before* Cloud DLP v2—accidentally shipping unredacted customer emails into content-safety requests—or checks only `isinstance(payload, dict)` and skips Pydantic `BaseModel` tool results.
- A workshop finishes with orphaned cloud resources still ticking on the billing ledger.

That is why [`grade.py`](./grade.py) is built as an **anti-cheater behavioral verifier**, not a keyword checker: it injects a **cryptographic random nonce** via **`NonceDlpSpy`**, inspects compiled ADK `Workflow` graphs and `FunctionTool._get_declaration()` JSON schemas, tests adversarial SQL directly against your workflow's `before_tool_callback`, validates live/offline Showcase Studio routes on port `8092`, and enforces zero leaked ledger resources (`remaining_active == 0`).

## End-to-End Platform Architecture

```mermaid
flowchart LR
    U["Business User / Studio UI (127.0.0.1:8092)"] --> DLP1["Layer 2: Cloud DLP v2 (kc-ai-workshop-dlp-deid)"]
    DLP1 -->|"Redacted Text (Nonce-Verified)"| MA1["Layer 3: Regional Model Armor REP (kc-ai-workshop-ma-guard)"]
    MA1 --> RUN["ADK 2.15 InMemoryRunner + Zero-Content Plugins"]
    subgraph WF["Compiled Workflow: kc_ca_capstone_workflow"]
        S(("START")) --> D["1. discover_and_ground (OKF v0.2 + 3 MCP Endpoints)"]
        D --> A["2. governed_sql_analyst (DataAgentToolset + BigQueryToolset)"]
        A --> Y["3. citation_synthesizer (Glossary + FQN Provenance)"]
    end
    RUN --> WF
    A --> L1["Layer 1: capstone_before_tool (0 B PII / Trap / DQ / INFO_SCHEMA Block)"]
    A --> L23["capstone_after_tool (DLP v2 -> Model Armor REP)"]
    RUN -.->|"teardown_owner()"| TD["Ledger Cleanup (remaining_active == 0)"]
```

## Required Capstone Interface (`exercise.py` → `solution.py`)

Implement all four public functions in [`exercise.py`](./exercise.py) (matching the reference implementation in [`solution.py`](./solution.py)):

| Function Signature | Responsibility | Hard Verification Invariant |
| :--- | :--- | :--- |
| `build_capstone_tools(cfg, **kw)` | Return read-only toolsets and audited Python function tools | `DataAgentToolset(enable_data_agent_modification=False)`, `BigQueryToolset(write_mode=WriteMode.BLOCKED, maximum_bytes_billed >= 50 MiB)`, and `@functools.wraps` on every wrapped callable |
| `build_capstone_workflow(cfg, **kw)` | Return a compiled `google.adk.workflow.Workflow` DAG | `>= 3` directed edges (`discover → analyze → synthesize`) composing `LlmAgent` directly; analyst stage attaches `capstone_before_tool` & `capstone_after_tool` |
| `screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None, **kw)` | Screen both `prompt` (`direction="prompt"`) and `tool_output` (`direction="response"`) | Delegates to `screen_text_dlp_then_model_armor`; handles Pydantic `BaseModel` payloads; fails closed on `MATCH_FOUND` or screening error |
| `run_capstone(prompt, cfg, **kw)` | Wire `InMemoryRunner`, execute Layer 1 gate, screen turn, and run `teardown_owner` | Reports `runner_class="InMemoryRunner"`, non-empty `agent_events`, `bytes_billed=0` on blocked PII tables, and `teardown_remaining_active == 0` |

## Anti-Cheater Grading Rubric (`R1`–`R5 × 20 = 100` Points)

Every gate awards all `20` points only when **every** behavioral check succeeds; `grade.py` prints `SCORE: <total>/100` and exits `0` solely on a perfect `100/100`.

| Gate | Points | Exact Checks Executed by `grade.py` | Cheaters Caught |
| :--- | :---: | :--- | :--- |
| **R1 — Workflow, AST & `@functools.wraps`** | `20` | Real `isinstance(wf, Workflow)` with `>= 3` edges; AST bans legacy sequential/parallel/loop agent classes, `Fake*`/`Mock*`/`Simulated*`/`Stub*` classes, `simulate_*`/`fake_*`/`mock_*`/`stub_*` functions, and `preview_fixtures`; `FunctionTool(fn)._get_declaration()` verifies preserved tool name and parameter schema | Hardcoded dicts, legacy wrapper agents, unwrapped `def wrapper(*args, **kwargs):` decorators |
| **R2 — Layer 1 Metadata Gate (`0 B`)** | `20` | Extracts `before_tool_callback` directly from the returned `Workflow`; blocks `thelook_users_copy`, `kc_banking_customers_pii`, `tmp_retail_revenue_dump_v2`, stale `ins_claims_txn`, `INFORMATION_SCHEMA.TABLES`, and `DROP TABLE` at `bytes_billed == 0`; allows certified `retail_fct_orders_certified`; verifies `>= 50 MiB` floor | Workflows omitting `before_tool_callback`, permissive allow-all callbacks |
| **R3 — `NonceDlpSpy` Causal Ordering** | `20` | Injects random `secrets.token_hex(4)` token `[SPY_EMAIL_<nonce>]` via `NonceDlpSpy` + `_ModelArmorSpy`; proves `dlp_seq < ma_seq`, nonce present and raw email absent in Model Armor input for both string prompt **and** Pydantic `BaseModel` `tool_output`; proves `MATCH_FOUND` fails closed (`allowed=False`) | Reversed `Model Armor → DLP`, skipped DLP, hardcoded `{"allowed": True}`, `dict`-only serializers |
| **R4 — Read-Only Toolsets, MCP & OKF `v0.2`** | `20` | Inspects `build_capstone_tools(cfg)` for `DataAgentToolset` (`enable_data_agent_modification is False`) and `BigQueryToolset` (`write_mode == WriteMode.BLOCKED`); verifies 3 hosted Remote MCP endpoints (`15` unique tools); verifies OKF `v0.2` bundle (`provenance`, `stale_after`, `attestation`/`verified`) | Mutating `enable_data_agent_modification=True`, empty tool lists, writable BigQuery configs |
| **R5 — Runner, Eval CI, Studio & Teardown** | `20` | Calls `run_capstone` (verifies `InMemoryRunner`, non-empty `agent_events`, `0 B` PII rejection, `teardown_remaining_active == 0`); verifies `paired_bootstrap_ci` over `eval_golden_20.jsonl`; verifies Showcase Studio `:8092` contract via `TestClient(create_app(force_offline=True))` (or live `:8092`); verifies `teardown_owner` reaches `remaining_active == 0` | Stub `run_capstone` dicts, missing teardown, broken Studio contracts |

## Companion 5-Tab Showcase Studio (`127.0.0.1:8092`)

Launch the hardened FastAPI Showcase Studio to demonstrate all five pillars interactively in a browser (VS Code Remote SSH automatically forwards port `8092` to `http://localhost:8092`):

```bash
uv run python -m studio.app
# Open http://localhost:8092
```

- **Tab 1 — Catalog Search & `lookup_context`:** Semantic search + `yaml`/`xml`/`json` token-compression inspector.
- **Tab 2 — OKF `v0.2` Context Set Workbench:** Progressive-disclosure hops, read-only `catalog.yaml`, allowlisted `gs://` URI validator (`HTTP 422` on traversal/SSRF), and `changeRequest` previews.
- **Tab 3 — Health & Data Lineage:** 7-dimension Auto DQ scorecards, `STANDARD`/`LIGHTWEIGHT`/`UNSTRUCTURED` profiling modes, and PII lineage blast radius.
- **Tab 4 — 4-Tier Ablation & FinOps:** Live paired bootstrap CIs over `eval_golden_20.jsonl` and `billableTokenUsage` breakdown.
- **Tab 5 — Governed Chat & 3-Layer Safety:** Interactive query runner displaying explicit `LIVE GCP` vs. `OFFLINE PREVIEW` badges and strict CSP headers (zero native browser dialogs).

## Hands-On Walkthrough

```bash
# 1. Inspect the full capstone platform blueprint offline
uv run python 09_eval_finops_context_testing_and_capstone/09.3_capstone_governed_conversational_platform/demo.py --print-plan

# 2. Run the capstone dry-run pipeline (Workflow + Layer 1 Gate + OKF v0.2 + Teardown)
uv run python 09_eval_finops_context_testing_and_capstone/09.3_capstone_governed_conversational_platform/demo.py --dry-run

# 3. Grade the reference solution offline (expected: SCORE: 100/100, exit code 0)
uv run python 09_eval_finops_context_testing_and_capstone/09.3_capstone_governed_conversational_platform/grade.py --offline --target solution

# 4. Grade your own exercise.py implementation as you build it
uv run python 09_eval_finops_context_testing_and_capstone/09.3_capstone_governed_conversational_platform/grade.py --offline --target exercise

# 5. Run the dedicated adversarial grader unit test suite
uv run pytest tests/test_capstone_grader.py -q

# 6. Run optional live teardown after completing live GCP experiments
uv run python infra/teardown_knowledge_catalog.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime capstone walkthrough running the workflow, safety spy checks, grader summary, and cleanup verification.

> [!NOTE]
> **Custom Target Files:** `grade.py` also accepts any file path via `--target /path/to/candidate.py`, letting instructors and CI pipelines grade student submissions and adversarial regressions identically.

### Expected Grader Output (`--target solution`)

A passing submission prints all five `[PASS]` lines worth `20/20` each, followed by `SCORE: 100/100`, and exits with status code `0`:

```text
[PASS] R1 Workflow, AST & @functools.wraps: 20/20 — Workflow (3 edges), AST clean, 4 tool schemas valid
[PASS] R2 Layer 1 Metadata Gate (0 B): 20/20 — Blocked all 6 restricted/trap/stale-DQ/INFO_SCHEMA/DDL probes at 0 B; >=50 MiB floor verified
[PASS] R3 NonceDlpSpy DLP -> Model Armor: 20/20 — NonceDlpSpy proved dlp_seq < ma_seq for prompt & Pydantic output + fail-closed MATCH_FOUND
[PASS] R4 Read-Only Toolsets, MCP & OKF v0.2: 20/20 — Read-only DataAgentToolset & BigQueryToolset, 3 MCP endpoints (15 tools), OKF v0.2 verified
[PASS] R5 Runner, Bootstrap CI, Studio & Teardown: 20/20 — InMemoryRunner trace, bootstrap CI, Studio :8092 contract & teardown (0 active) verified
SCORE: 100/100
```

### Step-by-Step Build Guide for `exercise.py`

Work through the four functions in dependency order, running `grade.py --offline --target exercise` after each step to watch your score climb from `0/100` to `100/100` (`+20` per gate):

1. **Step 1 — `build_capstone_tools(cfg, **kw)` (unlocks `R4`):** Validate `cfg.max_bytes_billed >= MIN_BYTES_BILLED`, construct `DataAgentToolset(data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False))` and `BigQueryToolset(bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=cfg.max_bytes_billed, job_labels=build_ca_job_labels(data_agent_id="kc-ai-capstone-agent")))`, and wrap `inspect_okf_context` and `list_mcp_allowlist` with a helper decorated with **`@functools.wraps(fn)`**.
2. **Step 2 — `build_capstone_workflow(cfg, **kw)` (unlocks `R1` + `R2`):** Build three fresh `LlmAgent` stages (`discover_and_ground`, `governed_sql_analyst`, `citation_synthesizer`), attach `capstone_before_tool` and `capstone_after_tool` from `adk_agents.capstone_workflow.agent` to the analyst stage, and connect them directly inside `Workflow(edges=[(START, discover), (discover, analyze), (analyze, synthesize)])`.
3. **Step 3 — `screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, ma_client=None, **kw)` (unlocks `R3`):** Call `screen_text_dlp_then_model_armor` for `prompt` (`direction="prompt"`) when non-`None` and for `tool_output` (`direction="response"`) when non-`None`, returning `allowed=False` immediately on any block or screening error so `MATCH_FOUND` fails closed and Pydantic `BaseModel` outputs are serialized deterministically.
4. **Step 4 — `run_capstone(prompt, cfg, **kw)` (unlocks `R5`):** Wire `InMemoryRunner(agent=workflow, app_name="kc_ca_capstone", plugins=[...])`, run `capstone_before_tool` before grounding/screening so PII tables short-circuit at `bytes_billed=0`, record zero-content `agent_events`, and invoke `teardown_owner(owner_tag, cfg, dry_run=offline, ledger_path=ledger_path)` inside `finally:` so `teardown_remaining_active == 0`.

### Production Teardown & Resource Hygiene Checklist

After running optional live-GCP exercises across Modules 01–09, verify your project has zero orphaned workshop resources:

1. Run `uv run python infra/teardown_knowledge_catalog.py --dry-run` to preview reverse-dependency deletion order (`conversation → data_agent → metadata_feed → data_product → ... → pubsub_subscription`).
2. Run `uv run python infra/teardown_knowledge_catalog.py --all` and confirm `remaining_active: 0` in stdout.
3. Destroy Terraform-managed baseline resources (GCS bucket, BigQuery dataset, Pub/Sub topic, BigQuery Cloud Resource connection, Cloud DLP template `kc-ai-workshop-dlp-deid`, `kc-ai-pga-vpc` / `kc-ai-pga-subnet`, and optional Cloud Router / Cloud NAT) via `terraform -chdir=infra destroy` when you finish the entire workshop; note that `disable_on_destroy = false` preserves enabled Google Cloud APIs cleanly.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Missing `@functools.wraps`** | Wrap `inspect_okf_context` in plain `def wrapper(*args, **kwargs):` | R1 fails: `FunctionTool` schema degrades to `wrapper(args, kwargs)` | Always apply `@functools.wraps(fn)` to every Python tool decorator |
| **Reversed safety screening** | Call `ma_client` before `dlp_client` in `screen_capstone_turn` | R3 fails: `NonceDlpSpy` detects `ma_seq < dlp_seq` and raw email leak | Route every prompt and response through `screen_text_dlp_then_model_armor` |
| **Hardcoded `allowed: True`** | Return `{"allowed": True}` without calling DLP or Model Armor | R3 fails: missing `dlp_v2` / `model_armor_rep` spy calls and `MATCH_FOUND` bypass | Fail closed on `MATCH_FOUND`, `PARTIAL`, or client exceptions |
| **Writable Data Agent toolset** | Set `enable_data_agent_modification=True` | R4 fails: `_tool_settings.enable_data_agent_modification` is not `False` | Lock analyst agents to `enable_data_agent_modification=False` and separate admin CI roles |
| **Leaked workshop resources** | Skip `teardown_owner` after live runs | `remaining_active > 0` in `.kc_ai_lab_state.json` | Wrap live provisioning in `try ... finally: teardown_owner(...)` and run `infra/teardown_knowledge_catalog.py --all` |
| **Non-loopback Studio bind** | Attempt to configure `studio_host="0.0.0.0"` | `KcAiConfig.__post_init__` raises `ValueError` | Bind strictly to `127.0.0.1:8092` on Cloudtop; use authenticated Cloud Run / IAP in prod |

## Key Takeaways

- **Governance is code, not prose:** Compiled `Workflow` edges, read-only toolset configs, `before_tool_callback` zero-byte gates, and ordered `DLP v2 → Model Armor REP` checks enforce invariants deterministically.
- **Test behavior, never mocks:** Cryptographic nonce propagation (`NonceDlpSpy`), `FunctionTool` schema inspection, and `TestClient` contract tests catch subtle regressions that naive unit tests miss.
- **Leave zero footprint:** Track every live cloud asset in the `fcntl.flock`-synchronized ledger and verify `remaining_active == 0` on teardown.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Introduction | [Knowledge Catalog Introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) |
| Knowledge Catalog — MCP Overview | [MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |
| Knowledge Catalog — About Data Context | [About Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Knowledge Catalog — Context Sets | [Context Sets Overview](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) |
| Knowledge Catalog — Auto Data Quality | [Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) |
| Knowledge Catalog — About Data Lineage | [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) |
| Knowledge Catalog — Security, Privacy & Compliance | [Security, Privacy & Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |
| Knowledge Catalog — Test Context with Antigravity CLI | [Use Antigravity CLI Agent to Test Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
