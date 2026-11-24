# Cheatsheet 06 — `adk` `2.15.0` CLI and Workshop Verification Quick Reference

> [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 06](../lectures/06_declarative_config_testing_and_first_deploy.md) | [Architecture 06](../architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md)

Every command and flag below is verified verbatim against `google-adk==2.15.0` CLI `--help` output (`l01_4`, `l04_3`, `l06_1`–`l06_4`).

## 1. All 13 `adk` `2.15.0` Top-Level Subcommands

| Subcommand | Purpose | Primary Workshop Stage |
| :--- | :--- | :--- |
| `adk create` | Scaffolds a new minimal starter agent directory interactively or via flags. | Basics (`l01_4`) |
| `adk run AGENT [QUERY]` | Runs an agent in interactive terminal chat or single-prompt mode. | Basics (`l01_4`, `l06_1`) |
| `adk web [AGENTS_DIR]` | Starts the local FastAPI server + interactive Web UI (`127.0.0.1:8000`). | Basics (`l01_4`) |
| `adk api_server [AGENTS_DIR]` | Starts the unauthenticated local FastAPI REST server (`127.0.0.1`). | Basics (`l01_4`) |
| `adk deploy {agent_engine,cloud_run,gke,docker}` | Packages and deploys an ADK agent to Vertex AI Agent Runtime, Cloud Run, GKE, or Docker. | Basics (`l06_3`–`l06_4`), Advanced, AgentCLI |
| `adk eval` | Executes evaluation sets (`*.evalset.json`) against an agent folder with rubric metrics. | Basics (`l06_2`), Advanced (`l07_1`) |
| `adk eval_set` | Creates and manages evaluation sets (`create`, `add_eval_case`, etc.). | Basics (`l06_2`), AgentCLI (`m02`) |
| `adk test [FOLDER]` | Runs pytest over agent JSON test files (`--rebuild` regenerates snapshots live). | Basics (`l06_2`) |
| `adk conformance {record,test}` | Replays recorded interactions (`spec.yaml` + `generated-recordings.yaml`) for behavioral regression checks. | Basics (`l06_2`, conceptual) |
| `adk optimize` | Optimizes root agent instructions with GEPA (`--sampler_config_file_path`). | AgentCLI (`l02_3`) |
| `adk migrate session` | Migrates SQL session database schemas (`--source_db_url`, `--dest_db_url`). | Basics (`l04_3`) |
| `adk generate_agent_card` | Generates A2A `agent.json` agent cards (`--host 127.0.0.1 --port 8000 --create-file`). | Advanced (`l02_3`) |
| `adk telemetry {status,enable,disable}` | Views or toggles **ADK CLI usage analytics** (separate from OpenTelemetry tracing!). | Basics (`l01_4`) |

## 2. Local Development Flags (`adk run`, `adk web`, `adk api_server`)

| Flag | Commands | Default / Example | Operational Rule |
| :--- | :--- | :--- | :--- |
| `--host` | `web`, `api_server` | `127.0.0.1` | Always keep loopback `127.0.0.1` for local dev (never expose unauthenticated servers on `0.0.0.0`). |
| `--port` | `web`, `api_server` | `8000` | Change port (e.g., `8000` vs `8081`) when running local MCP servers alongside `adk web`. |
| `--reload_agents` | `run`, `web`, `api_server` | Off | Hot-reloads `.py` / `.yaml` agent edits without restarting the server. |
| `--max_llm_calls` | `web`, `api_server` | Unbounded (`0`) | Caps LLM invocations per turn; set `<= 12` during interactive testing. |
| `--session_service_uri` | `run`, `web`, `api_server` | Local `.adk` | Accepts `memory://`, `sqlite://<path>`, SQLAlchemy async URLs, or `agentengine://<id>`. |
| `--artifact_service_uri` | `run`, `web`, `api_server` | Local `.adk` | Accepts `memory://`, `file://<path>`, or `gs://<bucket_name>`. |
| `--memory_service_uri` | `run`, `web`, `api_server` | Default | Accepts `memory://`, `sqlite:///<path>`, `rag://<corpus_id>`, or `agentengine://<id>`. |
| `--use_local_storage` / `--no_use_local_storage` | `run`, `web`, `api_server` | `use_local_storage` | Controls automatic `.adk/` local storage when explicit service URIs are omitted. |
| `--otel_to_cloud` | `web`, `api_server` | Off | Exports OpenTelemetry traces and logs to Cloud Trace and Cloud Logging. |
| `--save_session`, `--replay`, `--resume` | `run` | Off | Saves JSON session transcripts on exit, replays scripted queries, or resumes saved JSON sessions. |
| `--state`, `--state_file`, `--jsonl`, `--timeout` | `run` | Off | Seeds initial JSON state, emits machine-readable JSONL events, or bounds turn duration (e.g., `30s`). |

## 3. Deployment and Migration Flags (Current vs. Deprecated)

| Command | Verified ADK `2.15.0` Flags to Use | Deprecated Flags to Avoid |
| :--- | :--- | :--- |
| `adk deploy agent_engine` | `--project`, `--region`, `--display_name`, `--description`, `--python_version 3.12`, `--otel_to_cloud`, `--service_account`, `--agent_engine_id`, `--agent_engine_config_file`, `--extra_packages`, `--worker_pool`, `--trigger_sources`, `--trigger_oidc_audience`, `--session_service_uri`, `--artifact_service_uri` | `--trace_to_cloud`, `--staging_bucket`, `--adk_app`, `--adk_app_object`, `--env_file`, `--requirements_file`, `--absolutize_imports` |
| `adk deploy cloud_run` | `--project`, `--region`, `--service_name`, `--port 8000`, `--python_version 3.12`, `--otel_to_cloud`, `--env KEY=VAL`, `--trigger_sources`, `--trigger_oidc_audience`, `--with_cloud_run_sandbox`, `--extra_packages`, `-- --no-allow-unauthenticated` | `--trace_to_cloud` (prefer `--otel_to_cloud`) |
| `adk migrate session` | `--source_db_url <old_sqlalchemy_url>` `--dest_db_url <new_sqlalchemy_url>` | Legacy `--db_uri` flags (renamed to `*_db_url`) |

Canonical Basics deployment invocation (`l06_3` and `l06_4`):

```bash
uv run --directory workshops/google-adk-basics adk deploy agent_engine \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region "${GOOGLE_CLOUD_REGION:-us-central1}" \
  --display_name "thelook-analyst-stage1" \
  --python_version 3.12 \
  --otel_to_cloud \
  m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst
```

## 4. Testing, Evaluation, and Conformance Commands

```bash
# Deterministic offline pytest suite (InMemoryRunner + ScriptedLlm v2 + adk_lab.fakes)
workshops/google-adk-basics/.venv/bin/pytest workshops/google-adk-basics/tests -q

# Run ADK evaluation sets with multi-run config and detailed console breakdown
uv run --directory workshops/google-adk-basics adk eval \
  m06_config_testing_and_first_deploy/l06_2_testing_agents \
  m06_config_testing_and_first_deploy/l06_2_testing_agents/eval_set.json \
  --num_runs 1 --parallelism 4 --print_detailed_results

# Execute ADK JSON agent tests under a folder
uv run --directory workshops/google-adk-basics adk test m06_config_testing_and_first_deploy/l06_2_testing_agents

# Conceptual replay mode (`adk conformance record` is WIP and `--mode live` is unimplemented in 2.15.0)
adk conformance test --mode replay path/to/conformance_cases
```

> [!IMPORTANT]
> **`adk telemetry` vs. OpenTelemetry Tracing:** Running `adk telemetry disable` turns off **CLI usage metrics only**. It does **not** disable agent OpenTelemetry tracing or control prompt payload logging. Control span payload capture explicitly with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `--otel_to_cloud`.

## 5. Workshop `adk_lab` and Verification CLIs

| Command | Mode | What It Checks or Performs |
| :--- | :---: | :--- |
| `uv run --directory workshops/google-adk-basics python -m adk_lab.preflight` | Live | Checks ADC, masked project ID, required GCP APIs, and active GA Gemini models (exit `2` on failure). |
| `python3 workshops/google-adk-basics/infra/bootstrap.py --dry-run` | Offline | Previews Terraform bootstrap commands without cloud calls. |
| `python3 workshops/google-adk-basics/infra/teardown.py --dry-run` | Offline | Lists active ephemeral cloud resources tracked in `.adk_lab_state.json`. |
| `python3 tools/verify_workshop.py google-adk-basics --strict-docs` | Offline | Runs all 6 verification gates (links, Markdown, Mermaid, retired models, ADK gold standard, AST lint). |
| `python3 tools/run_workshop_scripts.py --workshop google-adk-basics` | Offline | Runs every lesson `demo.py --offline`, `solution.py --offline`, `grade.py --offline`, and `exercise.py` stub check. |
| `python3 tools/verify_workshop.py google-adk-basics --live-gcp` | Live | Executes curated `tests/live_smoke.txt` lessons against Vertex AI and verifies clean teardown. |

## 6. Declarative `root_agent.yaml` Schema Check (`l06_1`)

ADK's `ToolConfig` schema enforces `extra='forbid'`. Never add a `module:` key under `tools:`; reference Python callables or built-in tool classes by dotted path under `name:` and pass constructor options under `args:`:

```yaml
name: thelook_yaml_analyst
model: gemini-3.8-flash
description: Declarative TheLook KPI analyst defined in YAML.
instruction: >
  Answer concise retail questions using your registered tools.
  Never invent revenue figures.
tools:
  - name: google.adk.tools.load_artifacts
  - name: m06_config_testing_and_first_deploy.l06_1_declarative_yaml_agents.tools.lookup_thelook_kpi
    args:
      default_limit: 5
```

Run a declarative YAML agent directly from the terminal using the folder path (not the `.yaml` file path):

```bash
uv run --directory workshops/google-adk-basics adk run \
  m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents \
  "Summarize top product categories"
```

## 7. Daily Developer Loop One-Liners

```bash
# Check CLI analytics status (separate from OpenTelemetry tracing)
uv run --directory workshops/google-adk-basics adk telemetry status

# Launch local Web UI safely on loopback with live agent reload and call ceiling
uv run --directory workshops/google-adk-basics adk web \
  --host 127.0.0.1 --port 8000 --reload_agents --max_llm_calls 12 .

# Run single-turn JSONL query for scripting and CI pipelines
uv run --directory workshops/google-adk-basics adk run --in_memory --jsonl --timeout 30s \
  m01_agent_foundations/l01_1_hello_agent_on_vertex_ai "List three key e-commerce KPIs."

# Migrate SQLite or Postgres session database schemas safely
uv run --directory workshops/google-adk-basics adk migrate session \
  --source_db_url "sqlite+aiosqlite:///./old_sessions.db" \
  --dest_db_url "sqlite+aiosqlite:///./new_sessions.db"
```

## Official References

- [ADK CLI API Reference](https://adk.dev/api-reference/cli/)
- [ADK Command-Line Interface Runtime Guide](https://adk.dev/runtime/command-line/)
- [ADK Web Interface (adk web) Guide](https://adk.dev/runtime/web-interface/)
- [ADK FastAPI Server (adk api_server) Guide](https://adk.dev/runtime/api-server/)
- [ADK Declarative Agent Configuration (YAML)](https://adk.dev/agents/config/)
- [ADK AgentConfig and ToolConfig Reference](https://adk.dev/api-reference/agentconfig/)
- [ADK Evaluation and Agent Testing Guide](https://adk.dev/evaluate/)
- [Deploying ADK Agents to Agent Runtime (adk deploy)](https://adk.dev/deploy/agent-runtime/deploy/)
