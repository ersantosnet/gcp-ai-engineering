# Governance Studio (`127.0.0.1:8086`)

Governance Studio is a loopback-only FastAPI web console built on ADK `2.15.0`'s `get_fast_api_app(...)`. It mounts the Stage 3 Capstone (`l07_2_capstone_governed_data_agent`) and renders three enterprise governance views backed by `infra/manifests/`, Cloud DLP + Regional Model Armor turn screening, and `agent_analytics.agent_events` telemetry.

## Run Locally (Loopback Only)

```bash
# Deterministic offline mode (zero GCP calls)
ADK_OFFLINE=1 uv run --directory workshops/google-adk-advanced python studio/app.py

# Live Google Cloud mode (requires GOOGLE_CLOUD_PROJECT & GOOGLE_CLOUD_REGION=us-central1)
uv run --directory workshops/google-adk-advanced python studio/app.py
```

Open `http://127.0.0.1:8086` in your browser (automatically forwarded over VS Code Remote SSH on Cloudtop).

## HTTP Endpoints

| Route | Method | Format | Purpose |
| :--- | :---: | :--- | :--- |
| `/health` | `GET` | JSON | Service health, loopback bind metadata, mounted capstone name, and active mode |
| `/` | `GET` | HTML | Governance Studio overview cards plus interactive DLP-first turn screening tester |
| `/policies` | `GET` | HTML | Turn-by-turn DLP-before-Model-Armor (repository blueprint rule) and Model Armor verdicts |
| `/api/policies` | `GET` | JSON | Structured policy decision log, regional endpoint, and `floor_settings_mutated: false` |
| `/api/policies/screen` | `POST` | JSON | Runs Cloud DLP -> Regional Model Armor screening on submitted text and tool output |
| `/identity` | `GET` | HTML | Agent Identity SPIFFE principal, IAM roles, Agent Registry URN bindings, and Gateway caps |
| `/api/identity` | `GET` | JSON | Manifest-backed identity, registry, and gateway constraint summary |
| `/events` | `GET` | HTML | Filterable `agent_analytics.agent_events` telemetry timeline |
| `/api/events` | `GET` | JSON | Structured telemetry timeline and `trace_content_capture` privacy state |
| `/list-apps` | `GET` | JSON | Native ADK endpoint confirming `["l07_2_capstone_governed_data_agent"]` |

## Security & UI Engineering Controls

- **Loopback Binding Only:** `main()` binds strictly to `127.0.0.1:8086` (`STUDIO_HOST = "127.0.0.1"`), while `create_app()` leaves `bind_host` unset so Starlette `TestClient` tests execute cleanly.
- **Accessible Inline Feedback:** Uses `<div role="status" aria-live="polite">` and `<div role="alert">` banners with `textContent` updates—zero native browser dialogs and zero unsafe HTML injection.
- **Sanitized Outputs:** All API responses pass through `adk_lab.sanitizer.sanitize_dict` so raw project numbers, credentials, and hostnames are never exposed.

## Verification

```bash
workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests/test_studio.py -q
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
