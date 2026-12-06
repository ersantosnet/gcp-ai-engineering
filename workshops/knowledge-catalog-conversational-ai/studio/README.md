# Companion Showcase Studio (`127.0.0.1:8092`)

Interactive 5-tab FastAPI + zero-framework SPA demonstrating Knowledge Catalog discovery, OKF `v0.2` Context Sets, Auto DQ & PII lineage blast radius, 4-tier NL2SQL ablation with paired bootstrap CIs, and the 3-layer defense-in-depth safety gate.

## Launch

```bash
# Offline UI preview (visibly badged OFFLINE PREVIEW)
KC_AI_STUDIO_OFFLINE=1 uv run python -m studio.app

# Live GCP mode (requires valid GOOGLE_CLOUD_PROJECT and ADC; badged LIVE GCP)
uv run python -m studio.app
```

Open `http://localhost:8092` (VS Code Remote SSH forwards loopback `127.0.0.1:8092` automatically). If running alongside another workshop's Studio on port `8092`, override the port with `KC_AI_STUDIO_PORT=8093`.

## Endpoints & Security Controls

| Route | Purpose |
| :--- | :--- |
| `GET /` | Static SPA shell with strict CSP (`default-src 'self'; script-src 'self'; frame-ancestors 'none'`) |
| `GET /api/health`, `GET /health` | Loopback health status and active `LIVE GCP` / `OFFLINE PREVIEW` badge |
| `GET /api/config` | Active configuration summary, `50 MiB` billing floor, and hosted MCP endpoints |
| `POST /api/tab1/search` | Filtered `search_entries` and YAML/XML/JSON `lookup_context` token compression |
| `POST /api/tab2/okf` | OKF `v0.2` progressive-disclosure loader with allowlisted `gs://` URI validation (`HTTP 422` on traversal/SSRF) |
| `GET /api/tab3/health-lineage` | 7-dimension Auto DQ scorecards, profiling modes, and PII lineage edges |
| `GET /api/tab4/ablation-finops` | 4-tier paired bootstrap 95% CIs and `DATA_DOCUMENTATION` `billableTokenUsage` cost breakdown |
| `POST /api/tab5/chat` | Layer 1 Metadata Gate (`0 B`) -> Layer 2 Cloud DLP v2 -> Layer 3 Regional Model Armor REP |

`preview_fixtures.py` is strictly isolated for Studio `OFFLINE PREVIEW` and is never imported by any lesson script, notebook, or ADK agent. All frontend rendering uses safe DOM `textContent` APIs, non-blocking ARIA banners, and native `<dialog>` modals (zero native browser popups).

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
