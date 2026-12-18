# Lesson 07.3 — End-to-End ADK Workflow Consumer

Putting read-only OKF bundle exploration, BigQuery SQL execution, and Git-backed concept authoring inside a single monolithic agent violates the principle of least privilege (`OWASP ASI02`). If an indirect prompt injection hidden inside an untrusted Markdown document tricks a browsing turn, a monolithic agent suddenly holds SQL execution and file-write privileges in the same context. This lesson wires all **four separated, identifier-safe Google ADK `2.15.0` packages** under `adk_agents/` into a compiled **`Workflow` DAG** using direct `LlmAgent` edges, `BigQueryToolset(WriteMode.BLOCKED)`, `@functools.wraps` schema preservation, and fail-closed `before_tool_callback` / `after_tool_callback` hooks.

**Foundations Bridge:** [07 · Scale on GCP: Agent Development Kit (ADK) & Managed Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) introduces ADK tool declarations, multi-stage agent execution, and session runners on Google Cloud.

## 🧠 Intuition First

Think of a surgical operating suite instead of one all-purpose workshop bench. The **radiologist** reads scans and marks the target, the **surgeon** operates with read-only telemetry instruments under strict checklists, the **archivist** drafts updated medical charts in dry-run review mode, and the **case coordinator** compiles the final signed report. Nobody hands a scalpel to the librarian or gives the external intake desk direct database write credentials.

Workshop #14 enforces that exact separation across four Python-identifier ADK `2.15.0` packages under `adk_agents/` (every package loads `data/bundles/` lazily at tool-call time and defaults to `gemini-3.8-flash` on the `global` endpoint):

1. **`adk_agents/bundle_navigator/`:** Strictly read-only OKF v0.3 scanner, concept inspector (with `superseded_by` resolution and spotlighting), and hosted Remote MCP allowlist reporter—**zero BigQuery execution tools or write privileges**.
2. **`adk_agents/attested_analyst/`:** Parameterized BigQuery analytics agent wired with `google.adk.integrations.bigquery.BigQueryToolset` (`WriteMode.BLOCKED`, `maximum_bytes_billed >= 50 MiB`), deterministic `verify_sql_attestation`, Layer 1 `before_tool_callback` (`0 B` billed), and Layer 2 -> Layer 3 `after_tool_callback` (Cloud DLP v2 -> Regional Model Armor REP).
3. **`adk_agents/okf_enricher/`:** OKF v0.3 authoring agent whose `plan_enrichment_write(..., dry_run=True)` defaults to dry-run unified diffs, rejects dropping `# Schema` / `## Computation` / `sources`, refuses to fabricate or alter `verified` sign-offs, and delegates one-sentence `index.md` summaries to `gemini-3.5-flash-lite`.
4. **`adk_agents/okf_capstone_workflow/`:** Compiled `google.adk.workflow.Workflow` chaining **`START -> navigate_okf_bundle -> attested_bq_analyst -> citation_synthesizer`** via **direct `LlmAgent` edges** (zero `AgentNode` wrappers and zero deprecated ADK 1.x sequential/parallel/loop orchestrators).

```mermaid
flowchart LR
    START_NODE(("START")) --> NAV["Stage 1: navigate_okf_bundle (Read-Only OKF Scan + MCP Allowlist, Zero BQ Tools)"]
    NAV --> ANALYST["Stage 2: attested_bq_analyst (BigQueryToolset WriteMode.BLOCKED + verify_sql_attestation)"]
    ANALYST --> SYNTH["Stage 3: citation_synthesizer (Citations, Trust Tiers, Attested job_id)"]
    ANALYST --- CB1["before_tool_callback: Layer 1 Trust and SQL Gate (0 B)"]
    ANALYST --- CB2["after_tool_callback: Layer 2 DLP v2 -> Layer 3 Model Armor REP"]
    ENRICH["Separate Package: okf_enricher (dry_run=True, Non-Shrinkage, No Fake verified)"] -.->|"Offline PR Review"| NAV
```

## Four Separated ADK `2.15.0` Packages & Privilege Matrix

Each package exposes `agent` in `__init__.py` and `root_agent` in `agent.py` so `adk web --host 127.0.0.1 --port 8000 adk_agents` discovers all four agents cleanly without needing live cloud credentials at import time:

| Package | ADK Root Class | Registered Tools / Toolsets | Enforced Privilege & Safety Boundary |
| :--- | :---: | :--- | :--- |
| `adk_agents/bundle_navigator/` | `LlmAgent` | `scan_okf_concepts`, `inspect_okf_concept`, `list_hosted_mcp_allowlist` | Read-only navigation; **zero `BigQueryToolset`**; spotlighted body text |
| `adk_agents/attested_analyst/` | `LlmAgent` | `BigQueryToolset(WriteMode.BLOCKED)`, `verify_sql_attestation` | Read-only SQL `>= 50 MiB` cap; Layer 1 `before_tool_callback`; DLP -> Model Armor `after_tool_callback` |
| `adk_agents/okf_enricher/` | `LlmAgent` | `plan_enrichment_write`, `summarize_directory_for_index`, `preview_index_regeneration` | `dry_run=True` default; non-shrinkage (`# Schema`/`sources`); zero fabricated `verified` |
| `adk_agents/okf_capstone_workflow/` | `Workflow` | Direct `LlmAgent` edges (`>= 3` edges) | Combines Stage 1 -> Stage 2 -> Stage 3 via `Workflow` + `START` (zero `AgentNode`) |

## ADK `2.15.0` Ground-Truth Contracts (`@functools.wraps` & `InMemoryRunner`)

Three empirical ADK `2.15.0` + `google-genai 2.34.0` details prevent subtle runtime bugs in production workflows and in Lesson `07.4/grade.py`:

1. **Canonical BigQuery Import Path:** Always import `BigQueryToolset` from `google.adk.integrations.bigquery` and `BigQueryToolConfig`, `WriteMode` from `google.adk.integrations.bigquery.config` (never the legacy `google.adk.tools.bigquery` path).
2. **`@functools.wraps` & `parameters_json_schema`:** In `google-adk==2.15.0` + `google-genai==2.34.0`, `FunctionTool(fn)._get_declaration().parameters` is `None`; Gemini's typed tool schema lives in **`decl.parameters_json_schema["properties"]`**. If a custom audit decorator omits `@functools.wraps(fn)`, ADK sees `(*args, **kwargs)` and emits a broken schema (`args`/`kwargs` instead of `concept_id`, `bundle_path`, `dry_run`, `context_budget`), causing silent tool-call failures!
3. **Deterministic `Workflow` Execution with `InMemoryRunner`:** Passing a `Workflow` directly to `InMemoryRunner(node=workflow, app_name="okf_consumer")` executes every stage edge deterministically. Injecting `tests.fakes.ScriptedLlm` (a `BaseLlm` subclass with `LlmCapabilities(output_schema_and_tools=True)`) lets CI suites verify all three stages offline under `-W error::DeprecationWarning`.

### Migrating Cleanly from ADK `1.x` Patterns to ADK `2.15.0`

Teams upgrading legacy ADK `1.x` prototypes into Workshop #14 frequently hit four breaking changes:

| Concern | Legacy ADK `1.x` Pattern (Avoid) | Verified ADK `2.15.0` Pattern (Used Here) |
| :--- | :--- | :--- |
| **Multi-stage orchestration** | Deprecated sequential, parallel, or loop wrapper agents | Compiled `google.adk.workflow.Workflow(edges=[(START, s1), (s1, s2), (s2, s3)])` with direct `LlmAgent` edges |
| **BigQuery toolset import** | Legacy `google.adk.tools.bigquery` namespace | `google.adk.integrations.bigquery.BigQueryToolset` + `BigQueryToolConfig(write_mode=WriteMode.BLOCKED)` |
| **Tool schema inspection** | Reading `decl.parameters.properties` (returns `None` in `google-genai 2.34+`) | Reading `(decl.parameters_json_schema or {}).get("properties", {})` on `FunctionTool(fn)._get_declaration()` |
| **Bundle loading timing** | Parsing `data/bundles/` eagerly at module import time | Lazy resolution inside tool calls so `adk web` and unit tests import cleanly with zero credentials |

### Callback Execution Lifecycle Inside Stage 2 (`attested_bq_analyst`)

Every tool call attempted by Stage 2 traverses two deterministic ADK callback hooks automatically:

1. **Before Tool Execution (`make_trust_gate_before_tool(cfg)`):** Inspects `args` for `maximum_bytes_billed` (`>= 52_428_800`), resolves `concept_id` lazily if `concept_status` or `trust_tier` is omitted, extracts SQL from `args["query"]` or `args["sql"]`, and invokes `check_trust_gate()`. Returning a dict `{"blocked": True, "stage": "trust_gate_block", "bytes_billed": 0, ...}` short-circuits the tool call completely; returning `None` allows execution to proceed.
2. **After Tool Execution (`make_dlp_model_armor_after_tool(cfg, dlp_client=..., ma_client=...)`):** Passes the raw `tool_response` (whether `dict`, `str`, Pydantic v2 model, or dataclass) to `screen_text_dlp_then_model_armor(..., direction="response")`. Cloud DLP v2 redacts PII first, Regional Model Armor REP screens the redacted text second, and any `MATCH_FOUND`, `PARTIAL`, `FAILURE`, or exception returns a fail-closed `{"blocked": True, ...}` payload so raw tool output never reaches the synthesis stage.

### Optional Interactive Inspection with `adk web` on Cloudtop

When working interactively on Cloudtop over VS Code Remote SSH, bind the ADK Web UI strictly to loopback (`127.0.0.1`) on an explicit unprivileged port so VS Code forwards it automatically to your local browser:

```bash
cd workshops/open-knowledge-format
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
# Open http://localhost:8000 in your browser and select any of the 4 separated packages
```

Because each package (`bundle_navigator`, `attested_analyst`, `okf_enricher`, `okf_capstone_workflow`) uses a valid Python identifier directory name and exports `agent` in `__init__.py` plus `root_agent` in `agent.py`, ADK discovers all four independently.

## Read-Only Hosted Remote MCP Integration (`bundle_navigator`)

Stage 1 (`navigate_okf_bundle`) pairs local OKF v0.3 bundle scanning with Google Cloud's **three hosted Remote MCP endpoints (`15` unique tools)** under `MCP-Protocol-Version: 2026-07-28`, filtered strictly to a positive read-only allowlist (`ANALYST_READONLY_MCP_ALLOWLIST` in `okf_lab/catalog_bridge.py`):

| Hosted Remote MCP Endpoint | Total Tools | Read-Only Analyst `tool_filter` Allowlist | Mutating Tools Excluded |
| :--- | :---: | :--- | :--- |
| `https://dataplex.googleapis.com/mcp` | `3` | `search_entries`, `lookup_context`, `lookup_entry` | None (all `3` are read-only) |
| `https://dataplex.googleapis.com/mcp/data-products` | `11` | `get_data_product`, `list_data_products`, `get_data_asset`, `list_data_assets`, `get_operation` | `create_*`, `update_*`, `delete_*` (`6` tools blocked) |
| `https://datalineage.googleapis.com/mcp` | `1` | `search_lineage` | None (read-only lineage search) |

In addition to hosted Remote MCP, engineers inspecting custom `AspectType` definitions (`okf-concept-v03`) locally pair the workflow with **MCP Toolbox `v0.31.0+`** (`toolbox --prebuilt dataplex --stdio`), which adds `search_aspect_types` (distinct from any `list_aspect_types` guess). No local FastMCP server or localhost web server is ever started; `bundle_navigator` stays strictly read-only across both local files and Knowledge Catalog metadata.

## Code Walkthrough (`adk_agents/okf_capstone_workflow/agent.py`)

```python
import asyncio
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import WriteMode
from google.adk.runners import InMemoryRunner
from google.adk.tools.function_tool import FunctionTool
from google.adk.workflow import Workflow
from adk_agents.okf_capstone_workflow.agent import build_workflow
from adk_agents.bundle_navigator.agent import scan_okf_concepts
from okf_lab.config import OkfConfig

cfg = OkfConfig(project_id="acme-analytics-prod")
wf = build_workflow(cfg=cfg)
assert isinstance(wf, Workflow) and len(wf.edges) == 3

# Verify @functools.wraps preserved typed parameters in ADK 2.15.0 JSON schema
decl = FunctionTool(scan_okf_concepts)._get_declaration()
assert "context_budget" in (decl.parameters_json_schema or {}).get("properties", {})

# Inspect BigQueryToolset write mode on Stage 2 (`attested_bq_analyst`)
analyst_stage = wf.edges[1][1]
bq_sets = [t for t in analyst_stage.tools if isinstance(t, BigQueryToolset)]
assert bq_sets and bq_sets[0]._tool_settings.write_mode == WriteMode.BLOCKED
```

## 💥 Break-It Lab: Four ADK Governance Violations Caught Automatically

Run `demo.py --dry-run` to observe four common agent engineering mistakes failing fast:

1. **Missing `@functools.wraps` on a Tool Decorator:** Decorating `scan_okf_concepts` without `@functools.wraps` changes `decl.name` to `"_naive_wrapper"` and replaces all nine typed parameters with `["args", "kwargs"]` inside `decl.parameters_json_schema["properties"]`.
2. **Billing Cap Below the `50 MiB` Floor:** Calling `build_bigquery_toolset(max_bytes_billed=10_000_000)` raises `ValueError` immediately before any BigQuery toolset is constructed.
3. **Layer 1 `before_tool_callback` Blocking Unsafe Tool Calls at `0 B`:** Invoking `attested_bq_analyst`'s `before_tool_callback` with `query="DROP TABLE okf_workshop.orders"` or `concept_id="metrics/gross-margin-legacy"` returns `{"blocked": True, "bytes_billed": 0, ...}`, halting execution before BigQuery runs.
4. **Enricher Non-Shrinkage & Anti-Fabrication Guards:** Calling `plan_enrichment_write` on `tables/orders` while omitting `# Schema`, dropping `sources`, or fabricating a `verified` sign-off returns `allowed=False`, `written=False`, and explicit violation diagnostics while leaving `acme_retail_v03` untouched.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Audits all `4` ADK `2.15.0` packages, inspects `FunctionTool._get_declaration().parameters_json_schema`, runs `InMemoryRunner` with `ScriptedLlm`, and triggers all four Break-It checks offline (`--dry-run`). |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook inspecting each package's privilege boundary, callbacks, and `Workflow` trace interactively. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `audit_adk_package_boundaries`, `verify_tool_schema_preservation`, `exercise_stage2_callbacks`, and `run_scripted_workflow_trace`. |
| [`solution.py`](./solution.py) | Complete reference solution passing all offline assertions (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.3_end_to_end_adk_workflow_consumer/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 07_security_evaluation_and_capstone/07.3_end_to_end_adk_workflow_consumer/solution.py --dry-run
```

## Official Documentation Links

| Topic | Official Documentation Link |
| :--- | :--- |
| Build an Agent to Enrich Metadata | [Build an Agent to Enrich Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata) |
| Knowledge Catalog Remote MCP Reference | [Remote MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp) |
| Knowledge Catalog `lookupContext` API | [Retrieve Data Context (`lookupContext`)](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| OKF Reference Agent Implementation | [`src/reference_agent/agent.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/agent.py) |

## Next Lesson

Proceed to [Lesson 07.4 — Capstone Challenge & Anti-Cheater Grader](../07.4_capstone_challenge_and_anti_cheater_grader/README.md) to complete all five capstone deliverables and earn `100/100` on the deterministic anti-cheater `grade.py` harness.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
