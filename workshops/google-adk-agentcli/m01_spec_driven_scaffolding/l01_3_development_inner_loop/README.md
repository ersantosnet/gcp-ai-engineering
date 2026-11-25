# Lesson l01_3: Local Development Inner Loop (`playground`, `run`, `lint`)

> **Estimated time:** 40–50 minutes | **Level:** Intermediate | **Measured cost:** \$0.00 offline, < \$0.03 live (2 Gemini turns + 1 BigQuery query) | **Google Cloud services:** Vertex AI Gemini, BigQuery

## Why This Matters

Fast iteration separates productive agent engineering from slow deploy-and-pray cycles. `agents-cli==1.15.0` unifies three local inner-loop tools around your `reference_app/` directory: **`agents-cli playground`** for interactive debugging with live agent reload on `127.0.0.1:8080`, **`agents-cli run`** for scriptable single-turn and persistent-session (`--start-server` / `--session-id` / `--stop-server`) testing across local or remote endpoints (`--mode a2a|adk|adk_live`), and **`agents-cli lint`** to block syntax, style, spelling, and type errors before code ever reaches evaluation or CI.

## Learning Objectives

After completing this lesson, you will be able to:

1. Launch `agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents` safely on loopback for Cloudtop/VS Code port forwarding.
2. Execute multi-turn sessions using `agents-cli run` (`--start-server`, `--session-id`, `--stop-server`, `-v`, and remote `--url ... --mode [a2a|adk|adk_live]`).
3. Gate code changes with `agents-cli lint` (`ruff`, `codespell`, `ty`, and optional `--mypy` / `--fix`).
4. Exercise both `query_thelook_revenue_by_category` and `check_thelook_return_policy` inside a two-turn inner-loop session against a clean temporary copy of `reference_app/`.

## Intuition First

A one-off `agents-cli run` boots a fresh local ASGI server per prompt (roughly `1.8s` startup overhead per turn). Keeping the server warm with `--start-server` amortizes startup across a 10-turn debugging session and keeps in-memory session history intact:

```python
turns, cold_boot_s, turn_s = 10, 1.8, 0.4
one_off_total_s = turns * (cold_boot_s + turn_s)          # 22.0 seconds
persistent_total_s = cold_boot_s + turns * turn_s         # 5.8 seconds
speedup = one_off_total_s / persistent_total_s            # 3.79x faster
```

Running `agents-cli lint` locally before pushing catches syntax errors and unused imports in milliseconds instead of waiting minutes for a remote Cloud Build or GitHub Actions runner. See [Agent Loop From Scratch](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb) for the underlying turn/tool-execution cycle.

## Architecture

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CLI as agents-cli 1.15.0
    participant App as reference_app/app (127.0.0.1:8080)
    participant Tools as BigQuery + Return Policy
    Dev->>CLI: agents-cli lint (ruff / codespell / ty)
    CLI-->>Dev: 0 lint violations
    Dev->>CLI: Turn 1: Top 3 TheLook categories?
    CLI->>App: /run_sse (session_id=l01_3_session)
    App->>Tools: query_thelook_revenue_by_category(limit=3)
    Tools-->>App: Outerwear & Coats, Jeans, Sweaters
    Dev->>CLI: Turn 2: Return 620 USD coat after 10 days?
    App->>Tools: check_thelook_return_policy(620.0, 10)
    Tools-->>App: NEEDS_SUPERVISOR_APPROVAL
```

## What Changed

From `l01_2` (single-turn scaffolded query) to `l01_3` (multi-turn inner loop + quality gate), we add the deterministic return-policy verification tool and automated lint check:

```diff
--- l01_2_single_turn_scaffold
+++ workshops/google-adk-agentcli/reference_app
@@ -1,4 +1,6 @@
 app/agent.py
   + query_thelook_revenue_by_category(limit=5)
+  + check_thelook_return_policy(order_total_usd, days_since_delivery)
+  + ruff / agents-cli lint pre-promotion gate
+  + loopback-enforced playground (127.0.0.1:8080)
```

## Code Walkthrough

`reference_app/app/agent.py` implements `check_thelook_return_policy` with deterministic business rules and zero hidden fallbacks:

```python
def check_thelook_return_policy(order_total_usd: float, days_since_delivery: int) -> dict[str, Any]:
    if order_total_usd < 0:
        raise ValueError("order_total_usd must be non-negative.")
    if days_since_delivery < 0:
        raise ValueError("days_since_delivery must be non-negative.")
    ...
```

In `demo.py`, `build_playground_argv` rejects non-loopback binds and `run_lint_gate` verifies `app/` cleanly before executing the two-turn session:

```python
def build_playground_argv(*, host: str = "127.0.0.1", port: int = 8080, reload_agents: bool = True) -> list[str]:
    ...

def run_lint_gate(target_dir: Path) -> tuple[bool, str]:
    ...
```

## Run It

```bash
# Live default (2-turn Vertex AI + BigQuery session + ruff lint gate)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_3_development_inner_loop/demo.py

# Deterministic offline CI run
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_3_development_inner_loop/demo.py --offline

# Interactive local playground (loopback 127.0.0.1:8080)
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Persistent multi-turn CLI run example (inside reference_app/)
# agents-cli run "Top 3 categories?" --start-server --session-id dev-1
# agents-cli run "Return a 620 USD coat delivered 10 days ago?" --session-id dev-1
# agents-cli run --stop-server

# Verify reference solution offline
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_3_development_inner_loop/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) copies `reference_app/app` into a temp directory, injects a broken `app/broken_tool.py` with a syntax error and unused import, and verifies `run_lint_gate()` blocks promotion immediately:

```text
=== Stage 5 — Break-It (l01_3_development_inner_loop) ===
[offline] Break-It verified: lint gate blocked promotion (invalid-syntax: Expected `:`, found newline).
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline; live execution runs 2 turns guarded by `RunConfig(max_llm_calls=12)` and BigQuery `maximum_bytes_billed=50_000_000` (< \$0.03).
- **Workspace cleanup:** Both Stage 3 and Stage 5 operate exclusively on temp copies and delete them in `finally:`. Remember to stop any manual background server with `agents-cli run --stop-server`.
- **Cloud cleanup:** Confirm zero lingering ledger resources:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `build_playground_command(*, host="127.0.0.1", port=8080, reload_agents=True) -> list[str]` — enforce loopback-only binding (`127.0.0.1`, `localhost`, or `::1`).
2. `build_remote_run_command(url: str, mode: str, prompt: str) -> list[str]` — require HTTPS URL and `mode in {"a2a", "adk", "adk_live"}`.
3. `evaluate_return_policy_case(order_total_usd: float, days_since_delivery: int) -> str` — return `ELIGIBLE`, `NEEDS_SUPERVISOR_APPROVAL`, or `INELIGIBLE_WINDOW_EXPIRED`.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_3_development_inner_loop/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l01_2: Spec-Driven Scaffolding & Prototype](../l01_2_spec_and_scaffold_prototype/README.md)
- **Next lesson:** [Module 02: Quality Flywheel](../../m02_quality_flywheel/README.md) -> [Lesson l02_1: Evaluation Datasets & 17 Built-In Metrics](../../m02_quality_flywheel/l02_1_eval_datasets_and_metrics/README.md)
- **Companion hubs:** [Lecture 01](../../lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md) · [Architecture 01](../../architectures/01_spec_skills_and_inner_loop_topology.md) · [Cheatsheet 01](../../cheatsheets/01_agents_cli_command_matrix.md)

## Official Documentation

- [ADK Command-Line Runtime](https://adk.dev/runtime/command-line/)
- [ADK Web Interface](https://adk.dev/runtime/web-interface/)
- [Testing Agents on Agent Runtime](https://adk.dev/deploy/agent-runtime/test/)

## Go Deeper

- [Agent Loop From Scratch](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
