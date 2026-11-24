# Architecture 06 — Declarative YAML, Testing, and Agent Runtime Deploy Topology

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lecture 06](../lectures/06_declarative_config_testing_and_first_deploy.md) | [Cheatsheet 06](../cheatsheets/06_adk_cli_quick_reference.md)

## 1. Architectural Context and Design Mandate

Module 06 (`m06_config_testing_and_first_deploy`, Lessons `l06_1`–`l06_4`) closes the Stage 1 software delivery loop for the **TheLook Analyst**—moving from declarative YAML definitions (`l06_1`) through a deterministic offline testing pyramid (`l06_2`) to a live **Vertex AI Agent Runtime** deployment (`l06_3`) and graded Stage 1 Capstone (`l06_4` with `grade.py`).

Four engineering invariants anchor Module 06:
1. **Strict YAML Schema Hygiene (`ToolConfig`):** `root_agent.yaml` validates against `ToolConfig(extra='forbid')`, requiring dotted `name:` paths and optional `args:` while prohibiting the legacy `module:` key.
2. **Offline-First Deterministic Testing Pyramid:** Run fast `pytest` + `InMemoryRunner` + `ScriptedLlm` v2 + `adk_lab.fakes` on every commit (\$0.00), pair with `adk eval` / `adk test` for rubric checks, and teach `adk conformance test --mode replay` conceptually (noting `record` is WIP and `--mode live` is unimplemented in ADK `2.15.0`).
3. **Self-Contained Deployable `agent.py`:** Keep `l06_3/agent.py` and `l06_4/agent.py` importing only Python stdlib, `google.adk.*`, `google.genai.*`, and `google.cloud.*` (zero `adk_lab` imports inside `agent.py`) so `adk deploy agent_engine --python_version 3.12 --otel_to_cloud` boots cleanly on Agent Runtime without extra packaging errors.
4. **Zero-Orphan Runtime & Session Storage Cleanup:** Record every created `reasoningEngine` in `adk_lab.ledger` so `infra/teardown.py` purges Agent Runtime Sessions storage (\$0.30/GiB-month) before deleting the engine with `force=true`.

## 2. Primary System Topology

```mermaid
flowchart TB
    subgraph AUTHOR["Authoring Layer (l06_1, l06_4)"]
        YAML["root_agent.yaml<br/>(ToolConfig: name + args, no module:)"]
        CAP["l06_4 Capstone agent.py<br/>(Self-Contained: stdlib + google.adk + google.cloud)"]
    end

    subgraph VERIFY["Deterministic Verification Pyramid (l06_2)"]
        PT["pytest + InMemoryRunner<br/>(ScriptedLlm v2 + adk_lab.fakes + AgentLoader)"]
        EV["adk eval & adk test<br/>(*.evalset.json + JSON test specs)"]
        CF["adk conformance test --mode replay<br/>(Conceptual Replay Check)"]
        PT --> EV --> CF
    end

    subgraph DEPLOY["Vertex AI Agent Runtime (l06_3, l06_4)"]
        CLI["adk deploy agent_engine<br/>(--python_version 3.12 --otel_to_cloud)"]
        AE["Vertex AI Agent Runtime<br/>(reasoningEngines + Keyless SA)"]
        BQ[("BigQuery<br/>thelook_ecommerce (WriteMode.BLOCKED)")]
        GCS[("GcsArtifactService<br/>gs://project-adk-basics")]
        OT["Cloud Trace & Logging<br/>(Message Content Disabled)"]
        CLI --> AE
        AE --> BQ
        AE --> GCS
        AE -.-> OT
    end

    subgraph GRADE["Grading & Cleanup"]
        GR["l06_4/grade.py (5x20 = 100 pts)"]
        TD["infra/teardown.py (fcntl Ledger)"]
        AE --> GR --> TD
    end

    YAML --> PT
    CAP --> PT
    CF --> CLI
```

## 3. Execution and Control-Plane Sequence

```mermaid
sequenceDiagram
    participant Dev as Engineer / CI
    participant CLI as adk deploy agent_engine
    participant AE as Vertex AI Agent Runtime
    participant Ledger as adk_lab.ledger (.adk_lab_state.json)
    participant Grader as l06_4/grade.py
    participant Tear as infra/teardown.py

    Dev->>CLI: deploy --python_version 3.12 --otel_to_cloud l06_4
    CLI->>AE: Build Python 3.12 container & validate agent import
    AE-->>CLI: reasoningEngine resource name
    CLI->>Ledger: record_resource(kind="agent_engine", owner_tag="l06_4")
    Dev->>Grader: python grade.py --offline
    Grader->>AE: Query remote TheLook Analyst (KPI + artifact check)
    AE-->>Grader: Grounded JSON KPI + GCS artifact version + state
    Grader-->>Dev: Rubric Score 100/100 (R1..R5 PASS)
    Dev->>Tear: python infra/teardown.py
    Tear->>Ledger: acquire flock & read tracked engines
    Tear->>AE: Purge Sessions storage ($0.30/GiB-mo) then delete(force=True)
    Tear->>Ledger: Mark cleaned (0 active entries) & release flock
```

## 4. Service-to-Module and Component Contract Matrix

### Verification Layer Matrix (`l06_2`)

| Layer | Command / Tool | Network / Cost | Primary Strength | Known ADK `2.15.0` Boundary |
| :--- | :--- | :---: | :--- | :--- |
| **1. Unit & Contract** | `pytest` + `ScriptedLlm` v2 + `adk_lab.fakes` | Offline (\$0.00) | Deterministic tool calls, state assertions, `AgentLoader` across all 23 lessons. | Verifies wiring and contracts, not live Gemini reasoning quality. |
| **2. Trajectory & Rubric** | `adk eval` & `adk test` | Live or scripted | Evaluates tool trajectory accuracy and response rubrics from `*.evalset.json`. | Multi-run (`--num_runs`) incurs live token spend. |
| **3. Conformance Replay** | `adk conformance test --mode replay` | Offline replay | Strict comparison against `spec.yaml` + `generated-recordings.yaml`. | `adk conformance record` is WIP and `--mode live` is unimplemented in `2.15.0`. |
| **4. Capstone Grader** | `l06_4/grade.py --offline` | Offline (\$0.00; fails fast live if unconfigured) | End-to-end 5x20 (`100`-point) Stage 1 acceptance verification. | Live deploy verified separately via `l06_4/demo.py` (`90` QPM Agent Runtime quota). |

### Stage 1 Capstone (`l06_4`) Module Traceability

| Capstone Component | Originating Module | Verified Contract |
| :--- | :---: | :--- |
| `LlmAgent` + `App` + `gemini-3.8-flash` | `m01` | Dual enterprise env, `RunConfig(max_llm_calls=12)`, `event.is_final_response()`. |
| BigQuery-row Pydantic `output_schema` + `output_key` | `m02` | Validated JSON via injected `set_model_response` persisted to session state. |
| `BigQueryToolset` (`WriteMode.BLOCKED`, `50 MiB` cap) | `m03` | Canonical `google.adk.integrations.bigquery` import over `thelook_ecommerce`. |
| Scoped state (`user:`, `session`) + `GcsArtifactService` | `m04` | Re-fetched via `get_session()`; executive brief saved to `<project>-adk-basics`. |
| Self-contained `adk deploy agent_engine` + `grade.py` | `m06` | `--python_version 3.12 --otel_to_cloud`, ledger-tracked teardown. |

## 5. Architectural Trade-Offs and Anti-Patterns

- **Trade-Off — `root_agent.yaml` vs. Python `agent.py`:** YAML (`l06_1`) lowers boilerplate for simple prompt-plus-tool agents and simplifies non-engineer review, while Python `agent.py` unlocks dynamic `InstructionProvider` callables, custom `App` plugins, and type-checked Pydantic schemas. Note that `AgentConfig` carries an internal deprecation marker in `2.15.0` while CLI loaders continue supporting `root_agent.yaml`.
- **Trade-Off — Agent Runtime vs. Cloud Run Deploy:** Agent Runtime (`adk deploy agent_engine`) provides managed session/memory infrastructure and zero-idle compute billing (\$0.085/vCPU-hr active only); Cloud Run (`adk deploy cloud_run`, covered deeply in AgentCLI `l04_2`) offers arbitrary HTTP middleware and custom Dockerfiles.
- **Anti-Pattern 1 — Adding `module:` under `tools:` in `root_agent.yaml`:** `ToolConfig` sets `extra='forbid'` and immediately fails with `ValidationError`.
- **Anti-Pattern 2 — Using Deprecated `adk deploy` Flags:** Passing `--trace_to_cloud`, `--staging_bucket`, `--adk_app`, `--env_file`, or `--requirements_file` triggers deprecation warnings; use `--otel_to_cloud`, `--python_version 3.12`, and `.agent_engine_config.json`.
- **Anti-Pattern 3 — Importing `adk_lab` inside Deployable `agent.py`:** Causes container startup `ModuleNotFoundError` unless packaged via `--extra_packages`; keep `l06_3` and `l06_4` `agent.py` self-contained.

## 6. Security, Org-Policy, and Cost Guardrails

- **Startup Import Validation:** Keep default `--validate-agent-import` enabled on `adk deploy agent_engine` so packaging errors fail before traffic shifts.
- **Keyless Runtime Identity:** Pass `--service_account adk-basics-rt@<project>.iam.gserviceaccount.com` (zero JSON keys) with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
- **Active Compute vs. Unpurged Session Storage:** 100 Stage 1 capstone sessions cost ~\$0.868 total (tokens + BigQuery + active compute with idle time unbilled), whereas leaving `1.5 GiB` of unpurged Agent Runtime Sessions storage for 30 days adds \$0.450 continuously (\$0.30/GiB-month). Always finish with `infra/teardown.py`.

## 7. Reference Deployment Configuration and Capstone Rubric Criteria

Canonical ADK `2.15.0` Agent Runtime deployment command for `l06_3` and Stage 1 Capstone `l06_4` (avoiding deprecated `--trace_to_cloud` and `--staging_bucket`):

```bash
uv run --directory workshops/google-adk-basics adk deploy agent_engine \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region us-central1 \
  --display_name "thelook-analyst-stage1" \
  --python_version 3.12 \
  --otel_to_cloud \
  --service_account "adk-basics-rt@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com" \
  m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst
```

### Stage 1 Capstone (`l06_4/grade.py`) 100-Point Acceptance Matrix

| Rubric ID | Weight | Automated Assertion Verified by `grade.py` |
| :---: | :---: | :--- |
| **R1** | `20 pts` | Standalone `agent.py` (`<= 150` logical lines, zero `adk_lab` imports), canonical `BigQueryToolset` (`WriteMode.BLOCKED`, `>= 10 MiB`), and `App(plugins=[SaveFilesAsArtifactsPlugin()])`. |
| **R2** | `20 pts` | Cross-session `user:`/`app:` state persistence via `get_session()`, `temp:` eviction, and cold-start `{key?}` safety. |
| **R3** | `20 pts` | `SaveFilesAsArtifactsPlugin` registered on `App`, `thelook_executive_brief.txt` staged, and `load_artifacts` invoked cleanly. |
| **R4** | `20 pts` | Break-It guardrails: `WriteMode.BLOCKED` rejects `DROP TABLE` (`PermissionError`) and `maximum_bytes_billed` rejects oversized `CROSS JOIN` (`ValueError`). |
| **R5** | `20 pts` | Deploy spec (`--otel_to_cloud`, `--python_version 3.12`), `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and `adk_lab.ledger` teardown verify `0` orphaned resources. |

### Module 06 Acceptance Assertions

- `l06_1/root_agent.yaml` validates cleanly under `ToolConfig(extra='forbid')` with zero forbidden `module:` keys.
- `l06_2` passes deterministic `pytest` + `ScriptedLlm` v2 + `adk_lab.fakes` assertions and documents why `adk conformance test --mode replay` is conceptual in `2.15.0`.
- `l06_3` and `l06_4` pass `--offline` CI and curated `--live-gcp` serialized smoke runs, leaving `0` active entries in `.adk_lab_state.json` after `infra/teardown.py`.

## 8. Official Documentation References

- [ADK Declarative Agent Configuration (YAML)](https://adk.dev/agents/config/)
- [ADK AgentConfig and ToolConfig Reference](https://adk.dev/api-reference/agentconfig/)
- [ADK Evaluation and Agent Testing Guide](https://adk.dev/evaluate/)
- [ADK Deployment to Agent Runtime Overview](https://adk.dev/deploy/agent-runtime/)
- [Deploying ADK Agents to Agent Runtime (adk deploy)](https://adk.dev/deploy/agent-runtime/deploy/)
- [Agent Platform Runtime Quickstart for ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)
