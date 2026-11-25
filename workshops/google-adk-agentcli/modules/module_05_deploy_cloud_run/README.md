# Moved: `module_05_deploy_cloud_run`

This legacy module folder has been upgraded, hardened, and moved into the identifier-safe module structure for ADK 2.15 and `agents-cli` 1.15 (absorbing the custom FastAPI ASGI server pattern from `google-adk-advanced/deploy_00_fastapi_server`).

- **New Lesson Location:** [Lesson 4.2 — Deploy to Cloud Run with Triggers and IAP](../../m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/README.md)
- **Module Overview:** [Module 04 — Deployment Targets](../../m04_deployment_targets/README.md)
- **Workshop Home:** [Google ADK Agents CLI Workshop](../../README.md)

The new lesson enforces hardened containers (no embedded `.env`, `/health` probe instead of Cloud Run-reserved paths), Cloud SQL session secrets, Pub/Sub OIDC push triggers, and Identity-Aware Proxy (`--iap`).

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
