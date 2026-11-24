# Full-Stack Applications Catalog (`ai-apps/`)

This directory hosts standalone, production-hardened web and Progressive Web Applications (PWAs) built for local `uv` development and scale-to-zero **Google Cloud Run** deployment.

Where [`../learning/`](../learning/README.md) teaches concepts from first principles, [`../workshops/`](../workshops/README.md) provides multi-module curricula, [`../articles/`](../articles/README.md) captures engineering mental models, and [`../demos/`](../demos/README.md) showcases focused Google ADK and BigQuery AI reference patterns, `ai-apps/` contains complete end-user applications with hardened authentication, dual local/cloud persistence, offline-capable frontends, and end-to-end test suites.

## Applications Index

Each application below runs offline-first locally with `uv` and deploys to scale-to-zero Cloud Run with Cloud Firestore persistence:

| Application | Path | Local Port & Stack | Key Capabilities |
| :--- | :--- | :--- | :--- |
| **Stride — Personal and Family Time-Budgeting, Consistency & Goal-Measurement PWA** | [`stride/`](stride/README.md) | `127.0.0.1:8086` • Python `3.12`, FastAPI BFF, Vanilla ES-Module PWA, SQLite & Cloud Firestore, Cloud Run | Phone-first **Calm Daylight** PWA ([prototype](stride/static/prototype.html)) with two-tap quick logging, IndexedDB FIFO offline outbox, `100%`-sum daily `TimeBudget` & active-window pace, trailing 7d/30d consistency & reproducible `0`–`100` weighted discipline score, directional goal metrics with SVG trend charts, quiet-hours VAPID Web Push & SMTP reminders via OIDC cron, stateless Google Calendar/`.ics` time-blocking, Google OAuth 2.0 + PKCE + CSRF/CSP security, privacy-scoped household collaboration, and one-script [Cloud Run deployment](stride/deploy/deploy_cloud_run.sh). |

## Local Quickstart

```bash
# Sync dependencies, launch Stride on http://127.0.0.1:8086, and run backend + frontend tests
uv sync --directory ai-apps/stride
uv run --directory ai-apps/stride python -m stride.main

# Run automated pytest and Node.js ES-module test suites
uv run --directory ai-apps/stride pytest -v
node --test "ai-apps/stride/static/js/tests/*.test.mjs"
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). All applications in `ai-apps/` are licensed under the [Apache License, Version 2.0](../LICENSE) (`Apache-2.0`).

```text
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
SPDX-License-Identifier: Apache-2.0
```
