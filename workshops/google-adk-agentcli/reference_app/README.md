# TheLook Analyst (`reference_app/`) — Stage 4 Production Application

This directory is the single committed production application for the
**Production Lifecycle with Agents CLI on Google Cloud** workshop
(`workshops/google-adk-agentcli/`). Every lesson in Modules 01–05 copies this
directory into an isolated temporary workspace before running `agents-cli`
commands, evaluation suites, Terraform audits, or deployment workflows so the
committed baseline stays clean.

## Architecture Overview

- **`app/agent.py`** — Stage 4 `thelook_analyst` `LlmAgent` wrapped with
  `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})`,
  read-only BigQuery KPI queries (`maximum_bytes_billed=50_000_000`), deterministic
  return-policy verification, open Agent Skills (`SkillToolset` via
  `load_skill_from_dir()`), and lazy `BigQueryAgentAnalyticsPlugin` logging into
  `agent_analytics.agent_events`.
- **`app/fast_api_app.py`** — FastAPI ASGI wrapper built with ADK's
  `get_fast_api_app(..., bind_host=None)`, exposing `GET /health` and
  `POST /feedback` and defaulting local `__main__` runs to `127.0.0.1:8080`.
- **`agents-cli-manifest.yaml`** — Canonical `agents-cli==1.15.0` manifest
  targeting `agent_runtime` (`us-central1`, `agent_identity`, `github_actions`,
  `bq_analytics: true`).
- **`tests/eval/`** — Evaluation datasets (`thelook_eval_dataset.json`,
  `basic-dataset.json`), `eval_config.json`, `eval_config.yaml`, custom metric
  `metrics.py`, and GEPA `optimization_config.json` (`optimizer_model: gemini-3.8-flash`).
- **`deployment/terraform/` & `.github/workflows/`** — Single-project and
  multi-environment keyless Workload Identity Federation CI/CD templates.

## Quick Local Commands

```bash
# Copy environment template locally (never commit .env)
cp .env.example .env

# Run offline integration smoke test from the workshop root
ADK_OFFLINE=1 uv run --directory .. pytest reference_app/tests/integration/test_agent.py -q

# Launch local playground on loopback 127.0.0.1:8080
agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Inspect project metadata and run code quality checks
agents-cli info --json
agents-cli lint
```

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
