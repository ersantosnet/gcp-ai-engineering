# BigQuery AI Showcase Studio (`127.0.0.1:8091`)

> **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 09](../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) | [Official References](../references/README.md)

The **BigQuery AI Showcase Studio** is an interactive five-tab FastAPI and static-SPA web console that demonstrates all major capabilities of this flagship workshop across multi-industry and multimodal workloads. It binds strictly to loopback **`127.0.0.1:8091`** (`http://localhost:8091`) for automatic VS Code Remote SSH port forwarding and defaults to live, read-only parameterized BigQuery execution when Google Cloud Application Default Credentials (ADC) are active.

## Architecture & Mode Flow

```mermaid
flowchart LR
    Browser["Browser · http://localhost:8091"] --> App["FastAPI App · 127.0.0.1:8091"]
    App --> Guards["Pydantic v2 + CSP Headers + Allowlist"]
    Guards --> Provider["StudioDataProvider"]
    Provider -->|"ADC + Valid Project"| LiveBQ["LIVE BIGQUERY · Read-Only Parameterized SQL"]
    Provider -->|"Unauthenticated or Offline Toggle"| Preview["OFFLINE PREVIEW · preview_fixtures.py"]
    LiveBQ --> Safety["Cloud DLP v2 -> Regional Model Armor"]
```

## Quickstart

Launch the Studio from `workshops/bigquery-ai-ml-bigframes/` using the workshop virtual environment:

```bash
# Live BigQuery mode (uses GOOGLE_CLOUD_PROJECT and ADC; falls back to OFFLINE PREVIEW if unauthenticated)
uv run python -m studio.app

# Force visibly badged OFFLINE PREVIEW mode (zero GCP credentials or billing required)
BQ_AI_STUDIO_OFFLINE=1 uv run python -m studio.app

# Override loopback port (still bound strictly to 127.0.0.1)
BQ_AI_STUDIO_PORT=8091 uv run python -m studio.app
```

Open **`http://localhost:8091`** in your browser. VS Code Remote SSH detects the printed `http://localhost:8091` URL and forwards the port automatically.

## Execution Modes

| Mode | Header Badge | Project Badge | Data Backend |
| :--- | :--- | :--- | :--- |
| **`live`** | `LIVE BIGQUERY` | Masked runtime project ID (for example `gcp***wk`) | Read-only parameterized BigQuery SQL (`ScalarQueryParameter`, `maximum_bytes_billed >= 50 MiB`, caller billing project) plus Cloud DLP v2 before Regional Model Armor |
| **`offline_preview`** | `OFFLINE PREVIEW` | `offline-preview` | Deterministic local fixtures strictly isolated inside `studio/preview_fixtures.py` (never imported by workshop lessons) |

## Five-Tab Showcase & API Reference

All invalid payloads, out-of-range parameters, disallowed URI schemes, SSRF hosts, path-traversal segments, and unlisted Cloud Storage buckets fail deterministically with **HTTP `422`**.

| Method & Route | Tab / Vertical | Purpose & Key Response Fields |
| :--- | :--- | :--- |
| `GET /` | SPA Shell | Serves `static/index.html` (`200`) with strict CSP and ARIA five-tab navigation |
| `GET /api/health` (`GET /health`) | Health Probe | Returns `status`, `service`, `host`, `port`, `mode`, `badge`, `project_masked` |
| `GET /api/config` | Runtime Config | Returns `mode`, `badge`, `project_masked`, `studio_port`, `max_bytes_billed_floor`, `models`, `allowed_gcs_buckets`, `verticals` |
| `POST /api/tab1/sql-playground` | Tab 1 — Retail & Global E-Commerce | Runs `generate`, `classify`, `score`, `agg`, `translate`, or `pipe_finops`; returns `mode`, `badge`, `operation`, `sql`, `rows`, `token_estimate`, `cost_estimate_usd` |
| `POST /api/tab2/document-explorer` | Tab 2 — Insurance, Filings & Media | Validates `gcs_uri` against allowlisted `gs://` buckets and runs `raw-docai` or `layout-v1` parsing + chunking; returns `mode`, `badge`, `gcs_uri`, `parse_mode`, `chunk_size`, `blocks`, `chunks` |
| `POST /api/tab3/hybrid-rank` | Tab 3 — Capital Markets | Runs two-stage `AI.SEARCH` (`HYBRID`, `VECTOR`, `AUTO`) followed by positional `AI.RANK` (`semantic-ranker-default@latest`); returns `mode`, `badge`, `query`, `search_mode`, `candidates`, `reranked`, `ranker_model` |
| `POST /api/tab4/foundation-ml` | Tab 4 — FinTech, Supply Chain & Energy IoT | Benchmarks `tabfm_vs_xgb`, `timesfm3_multivariate`, or `causal_effect` (`AI.CAUSAL_EFFECT`); returns `mode`, `badge`, `scenario`, `metrics`, `series`, `summary` |
| `POST /api/tab5/safety-agent` | Tab 5 — Regulated Banking & Cross-Industry | Enforces Cloud DLP v2 strictly before Regional Model Armor (`modelarmor.<region>.rep.googleapis.com`), plus `agent_events` and GraphRAG preview; returns `mode`, `badge`, `verdict`, `dlp_findings_count`, `redacted_text`, `model_armor_verdict`, `audit_trace`, `agent_events`, `graph_preview` |

## Security & UI Guardrails

- **Loopback-Only Binding:** Bound strictly to `127.0.0.1` (`BQ_AI_STUDIO_PORT`, default `8091`).
- **HTTP Security Headers:** Every response sets `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and `Permissions-Policy`.
- **Parameterized Read-Only SQL:** User inputs pass exclusively through BigQuery `ScalarQueryParameter` bindings, validated against `bq_ai_lab.sql_guard` (`readonly_only=True`) and bounded by `maximum_bytes_billed >= 52,428,800` bytes (`50 MiB`).
- **GCS Allowlist & SSRF Defense:** `DocumentExplorerRequest` rejects non-`gs://` schemes, metadata/loopback hosts, path traversal (`..`), and unlisted buckets with HTTP `422`.
- **Safe DOM & Accessible Feedback:** Zero native browser blocking dialogs and zero raw HTML string insertion; feedback uses non-blocking auto-dismissing toasts, ARIA `role="status"` / `role="alert"` banners, and native `<dialog>` modals.

## License

Copyright 2026 Eri Santos (<https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/>) — Apache-2.0.
