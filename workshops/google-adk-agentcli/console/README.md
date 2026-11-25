# Stage 4 Production Ops Console (`workshops/google-adk-agentcli/console/`)

The **Production Ops Console** is a loopback-only FastAPI web dashboard built directly on ADK 2.15's `get_fast_api_app(...)` mounting `reference_app/` on `http://127.0.0.1:8087`.

## Quick Start (Loopback Only)

```bash
uv run --directory workshops/google-adk-agentcli python -m console.app --host 127.0.0.1 --port 8087
```

Open `http://127.0.0.1:8087` in your browser (VS Code Remote SSH automatically forwards port `8087` on Cloudtop).

## Routes & API Endpoints

| Route | Method | Format | Purpose |
| :--- | :---: | :---: | :--- |
| `/health` | `GET` | JSON | Liveness/readiness health check (`status: "ok"`, privacy capture status) |
| `/` | `GET` | HTML | Executive operations dashboard linking all four planes |
| `/deployments` | `GET` | HTML | Multi-target status (Agent Runtime, Cloud Run, GKE dry-run + Preview Gateway) |
| `/api/deployments` | `GET` | JSON | Filterable deployment inventory (`?target=agent_runtime\|cloud_run\|gke`) |
| `/evals` | `GET` | HTML | Latest OOTB/custom eval scores, online monitor config, and loss clusters |
| `/api/evals` | `GET` | JSON | Machine-readable evaluation & online monitor payload |
| `/traces` | `GET` | HTML | Cloud Trace explorer deep links & ADK 2.15 `agent_events` P95 summary |
| `/api/traces` | `GET` | JSON | Filterable trace records (`?status=OK\|ERROR`) |
| `/costs` | `GET` | HTML | Per-agent FinOps rollup from Detailed JSON & Preview FOCUS CSV exports |
| `/api/costs` | `GET` | JSON | Filterable cost attribution (`?agent=<name>`, preserving `unattributed`) |
| `/list-apps` | `GET` | JSON | Native ADK `get_fast_api_app` route listing mounted `reference_app/` agents |

## Verification

```bash
PYTHONDONTWRITEBYTECODE=1 workshops/google-adk-agentcli/.venv/bin/pytest workshops/google-adk-agentcli/tests/test_console.py -q
```

## UI & Security Standards

- Strictly binds `127.0.0.1` (`--host` refuses non-loopback addresses).
- Uses `/health` rather than Cloud Run-reserved paths.
- Uses accessible inline status regions (`role="status"` and `role="alert"`) and safe DOM updates (`textContent`) with zero blocking browser dialogs.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
