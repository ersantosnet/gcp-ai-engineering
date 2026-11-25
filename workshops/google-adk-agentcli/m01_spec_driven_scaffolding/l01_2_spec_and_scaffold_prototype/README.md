# Lesson l01_2: Spec-Driven Scaffolding & Prototype Workflow

> **Estimated time:** 40–50 minutes | **Level:** Intermediate | **Measured cost:** \$0.00 offline, < \$0.02 live (BigQuery <= 50 MB scan + 1 Gemini turn) | **Google Cloud services:** Vertex AI Gemini, BigQuery (`bigquery-public-data.thelook_ecommerce`), Agent Runtime

## Why This Matters

Scaffolding an agent without a written specification leads to unbounded SQL scans, duplicated agent boilerplate across notebooks or directories, and inconsistent runtime identities. `agents-cli==1.15.0` adopts a **prototype-first, spec-driven workflow**: declare your contract in `.agents-cli-spec.md`, stamp a single clean project with `agents-cli scaffold create --prototype`, record lifecycle parameters in `agents-cli-manifest.yaml`, and defer multi-environment Terraform/CI/CD until your quality metrics pass in Module 02.

In this workshop, that scaffolded Stage 4 project lives once in `reference_app/`. Every lesson clones `reference_app/` into a temporary workspace so you can verify manifests, run tools, and test breaking changes with zero drift against the committed baseline.

## Learning Objectives

After completing this lesson, you will be able to:

1. Author a Phase 0 specification gate (`.agents-cli-spec.md`) defining Problem Statement, Tools, Safety, and Deployment before generating code.
2. Construct a valid `agents-cli==1.15.0` `scaffold create` invocation using `--prototype`, `--root-agent-name`, `--cloud-run-identity-default agent_identity`, `--agent-runtime-identity-default agent_identity`, `--bq-analytics`, and `--agent-guidance-filename AGENT_GUIDANCE.md`.
3. Validate `agents-cli-manifest.yaml` invariants (project slug <= 26 characters, existing `agent_directory`, valid `deployment_target`).
4. Execute `query_thelook_revenue_by_category` with `maximum_bytes_billed=50_000_000` through `NestedAgentLoader` and `InMemoryRunner` on an isolated copy of `reference_app/`.

## Intuition First

BigQuery on-demand billing charges per TiB scanned (approximately \$6.25 per TiB after the monthly free tier). Setting `maximum_bytes_billed=50_000_000` (50 MB) bounds the worst-case query cost per tool call to a fraction of a cent:

```python
max_bytes = 50_000_000
tib = 1024 ** 4
price_per_tib_usd = 6.25
worst_case_query_usd = (max_bytes / tib) * price_per_tib_usd  # ~0.000284 USD
```

Similarly, capping the project slug at 26 lowercase characters prevents downstream GCP resource-name overflow when Terraform appends suffixes like `-app-sa` or `-images` (Cloud Run services and service account IDs enforce 30–63 character limits). Review [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) for typed tool contract design.

## Architecture

```mermaid
flowchart LR
    SPEC[".agents-cli-spec.md<br/>Problem, Tools, Safety, Deploy"] --> SCAF["agents-cli scaffold create<br/>--prototype --bq-analytics"]
    SCAF --> MAN["agents-cli-manifest.yaml<br/>acli_version: 1.15.0"]
    SCAF --> GUIDE["AGENT_GUIDANCE.md<br/>No nested GEMINI.md"]
    SCAF --> APP["app/agent.py<br/>LlmAgent + Gemini global"]
    APP --> BQ["query_thelook_revenue_by_category<br/>maximum_bytes_billed = 50 MB"]
```

## What Changed

From `l01_1` (environment & skills) to `l01_2` (spec-driven prototype), the application gains its specification gate, `1.15.0` identity defaults, and read-only BigQuery KPI tool:

```diff
--- l01_1_skills_only
+++ workshops/google-adk-agentcli/reference_app
@@ -1,3 +1,6 @@
+.agents-cli-spec.md                        # Phase 0 Spec Gate (4 mandatory sections)
+agents-cli-manifest.yaml                   # root_agent_name + agent_identity defaults
 app/skills/thelook-kpi-analyst/SKILL.md
+app/agent.py                               # query_thelook_revenue_by_category (50 MB cap)
+                                           # Gemini(..., client_kwargs={"location": "global"})
```

## Code Walkthrough

`reference_app/app/agent.py` wraps `Gemini` with explicit `client_kwargs={"location": ...}` so deployed containers in `us-central1` still route `gemini-3.8-flash` to the `global` publisher endpoint:

```python
def _build_model() -> Gemini:
    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    model_location = os.environ.get("GEMINI_MODEL_LOCATION", "global").strip() or "global"
    return Gemini(model=model_name, client_kwargs={"location": model_location})
```

`query_thelook_revenue_by_category` clamps `limit` to `[1, 20]` and enforces `MAX_BYTES_BILLED = 50_000_000`:

```python
def query_thelook_revenue_by_category(limit: int = 5) -> dict[str, Any]:
    ...
```

And `demo.py` validates both `.agents-cli-spec.md` and `agents-cli-manifest.yaml` before launching `InMemoryRunner`:

```python
def validate_spec_and_manifest(project_dir: Path) -> list[str]:
    ...
```

## Run It

```bash
# Live default (validates spec/manifest, tests scaffold create in temp dir, queries BigQuery live)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype/demo.py

# Deterministic offline CI run (injects FakeBigQueryClient + ScriptedLlm)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype/demo.py --offline

# Launch local playground on 127.0.0.1:8080 against reference_app/
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify the reference solution offline
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) validates an oversized mixed-case slug (`TheLook_Invalid_Project_Name_Over_26_Chars`) and a manifest pointing `agent_directory` to `nonexistent_dir`, proving both defects fail before any build or deploy runs:

```text
=== Stage 5 — Break-It (l01_2_spec_and_scaffold_prototype) ===
[offline] Break-It verified: rejected invalid name (2 error(s)) and broken manifest (4 error(s), e.g. Manifest agent_directory 'nonexistent_dir' does not exist on disk.).
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline; live execution stays under \$0.02 via `RunConfig(max_llm_calls=12)` and BigQuery `maximum_bytes_billed=50_000_000`.
- **Workspace cleanup:** All temporary scaffold directories and `reference_app/` copies live under `tempfile.mkdtemp()` and are removed automatically in `finally:`.
- **Cloud cleanup:** Confirm zero lingering ledger resources:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `validate_project_name(name: str) -> list[str]` — enforce lowercase `[a-z0-9-]`, leading letter, and `<= 26` chars.
2. `validate_manifest(manifest_path: Path) -> list[str]` — verify required keys, valid `deployment_target`, and existing `agent_directory`.
3. `build_scaffold_create_command(project_name, *, region="us-central1", prototype=True, bq_analytics=True) -> list[str]` — emit canonical `agents-cli==1.15.0` flags including `--root-agent-name` and `--agent-guidance-filename AGENT_GUIDANCE.md`.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l01_1: Agent Skills, Toolchain Setup & Preflight](../l01_1_skills_and_environment/README.md)
- **Next lesson:** [Lesson l01_3: Local Development Inner Loop](../l01_3_development_inner_loop/README.md)
- **Companion hubs:** [Lecture 01](../../lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md) · [Architecture 01](../../architectures/01_spec_skills_and_inner_loop_topology.md) · [Cheatsheet 01](../../cheatsheets/01_agents_cli_command_matrix.md)

## Official Documentation

- [Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [Deploy to Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [Create an ADK Agent on Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/create-an-adk-agent)

## Go Deeper

- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
