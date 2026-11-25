# TheLook Analyst Stage 4 — Agent Coding Guidance

This guidance file was configured via `--agent-guidance-filename AGENT_GUIDANCE.md`
when scaffolding the `thelook-analyst` project with `agents-cli==1.15.0`.

## Project Architecture

- **Root package:** `app/` exporting `agent`, `app`, and `root_agent` from `app/__init__.py`.
- **Agent definition:** `app/agent.py` defines `root_agent` (`LlmAgent`), read-only BigQuery
  tool `query_thelook_revenue_by_category`, deterministic policy tool
  `check_thelook_return_policy`, open Agent Skill `SkillToolset(skills=[thelook_skill])`,
  and `App(name="app", root_agent=root_agent, plugins=_build_plugins())`.
- **ASGI web wrapper:** `app/fast_api_app.py` builds the FastAPI application via
  `get_fast_api_app(..., bind_host=None)` with `GET /health` and `POST /feedback`.
- **Evaluation suite:** `tests/eval/` holds canonical `eval_cases` datasets
  (`thelook_eval_dataset.json`, `basic-dataset.json`), `eval_config.json`,
  `eval_config.yaml`, `metrics.py`, and GEPA `optimization_config.json`.

## Coding & Safety Conventions

1. Keep `GEMINI_MODEL` defaulted to `gemini-3.8-flash` routed to
   `GEMINI_MODEL_LOCATION=global` via `Gemini(model=..., client_kwargs={"location": ...})`.
2. Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` unless an explicit redaction
   pipeline is active.
3. Never commit `.env`, `uv.lock`, static service account JSON keys, or `*.tfvars`.
4. Bind local servers to `127.0.0.1` and keep container health checks on `/health`.
5. Run `agents-cli lint`, `pytest tests/integration/test_agent.py`, and
   `agents-cli eval run --fail-under FINAL_RESPONSE_QUALITY=0.8` before promoting builds.
