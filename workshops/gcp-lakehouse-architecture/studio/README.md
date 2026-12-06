# Google Cloud Lakehouse Architecture Studio (`127.0.0.1:8092`)

> **Navigation:** [Workshop README](../README.md) | [Gold-Standard Blueprint](../architectures/00_gold_standard_workshop_blueprint.md) | [Architecture ADRs](../architectures/README.md) | [Official References](../references/README.md)

The **Lakehouse Architecture Studio** is an interactive five-tab FastAPI and static-SPA web console bound strictly to loopback **`127.0.0.1:8092`** (`http://localhost:8092`) for automatic VS Code Remote SSH port forwarding. It reuses `lakehouse_lab.schemas` (strict Pydantic v2 `extra="forbid"`), `lakehouse_lab.medallion_model`, `lakehouse_lab.catalog_ops`, `lakehouse_lab.sql_runner`, and `lakehouse_lab.safety` directly with zero schema duplication.

## Architecture and Mode Flow

```mermaid
flowchart LR
    Browser["Browser · http://localhost:8092"] --> App["FastAPI App · 127.0.0.1:8092"]
    App --> Guards["CSP Headers · Rate Limiter · Pydantic v2"]
    Guards --> Provider["StudioDataProvider"]
    Provider -->|"ADC + Valid Project"| Live["LIVE · Read-Only GCP & Public REST"]
    Provider -->|"offline=True or LAKEHOUSE_STUDIO_OFFLINE=1"| Preview["OFFLINE PREVIEW · preview_fixtures.py"]
    Live --> Safety["Cloud DLP v2 -> Regional Model Armor"]
```

## Quickstart

Launch the Studio from `workshops/gcp-lakehouse-architecture/` using the workshop virtual environment:

```bash
# Live mode (uses GOOGLE_CLOUD_PROJECT and ADC; falls back to OFFLINE PREVIEW when unauthenticated)
uv run python -m studio.app

# Force visibly badged OFFLINE PREVIEW mode (zero GCP credentials or billing required)
LAKEHOUSE_STUDIO_OFFLINE=1 uv run python -m studio.app

# Override loopback port (validated 1024..65535; always bound strictly to 127.0.0.1)
LAKEHOUSE_STUDIO_PORT=8092 uv run python -m studio.app
```

Open **`http://localhost:8092`** in your browser. VS Code Remote SSH detects the printed `http://localhost:8092` URL and forwards the port automatically.

## Execution Modes

| Mode (`mode` field) | Header Badge | Project Badge | Backend Behavior |
| :--- | :--- | :--- | :--- |
| **`LIVE`** | `LIVE` | Masked runtime project ID (for example `acm***od`) | Parameterized read-only `us-central1` BigQuery `INFORMATION_SCHEMA.TABLE_STORAGE` (`maximum_bytes_billed >= 50 MiB`), read-only `US` public Iceberg REST `/v1/config` probes (`x-goog-user-project`), FQN-guarded Knowledge Catalog lookups, and Cloud DLP v2 strictly before Regional Model Armor. Never silently falls back to offline fixtures on runtime errors. |
| **`OFFLINE PREVIEW`** | `OFFLINE PREVIEW` | `offline-preview` | Strictly isolated deterministic fixtures in `studio/preview_fixtures.py` paired with real analytical `lakehouse_lab.medallion_model` calculations. Never imported by workshop lessons. |

## Five Tabs and API Routes

Invalid fields, unknown extra keys, out-of-range numbers, disallowed URI schemes, SSRF hosts, path-traversal segments (`..`, `%2e%2e`, `%252e%252e`, `\`, null bytes), and unlisted Cloud Storage buckets fail deterministically with **HTTP `422`**.

| Method and Route | Tab | Purpose and Key Response Fields |
| :--- | :--- | :--- |
| `GET /` | SPA Shell | Serves `static/index.html` (`200`) with strict CSP, light/dark toggle, and ARIA five-tab navigation |
| `GET /api/health` (`GET /health`) | Liveness Probe | Returns typed `HealthResponse` (`status`, `service`, `mode`, `region`, `public_catalog_location`, `port`, `version`) |
| `GET /api/config` | Runtime Metadata | Returns sanitized `mode`, `project_masked`, `region`, `public_catalog_location`, `port`, canonical models, and masked allowlisted GCS buckets |
| `POST /api/tab1/medallion-architect` | Tab 1 — Medallion Architect | Models Physical, Copy-on-Write Clone, Logical, and Hybrid amplification (`mode`, `pattern`, `amplification`, `comparison`, `ddl`, `iam_policy`, `aspect_json`) |
| `POST /api/tab2/storage-benchmarker` | Tab 2 — Storage Benchmarker | Benchmarks five storage formats, Iceberg CoW/MoR/v3 `.puffin` DV compaction, `100k` small-file curve, and `US` public Iceberg REST probe (`gs://lakehouse-public-data`, `gs://biglake-public-nyc-taxi-iceberg`) |
| `POST /api/tab3/federation-planner` | Tab 3 — Borderless Federation | Evaluates Cross-Cloud Connections (GA), Lakehouse Federated Catalogs, Cross-Cloud Materialized View Replicas, SAP BDC bidirectional sharing and WIF publish, plus CCI egress break-even |
| `POST /api/tab4/governance-inspector` | Tab 4 — Governance Inspector | Enforces fail-closed `validate_dataplex_fqn`: syntactically valid `INFORMATION_SCHEMA` FQNs return `HTTP 200` with `fqn_guard_allowed: false`, non-empty `fqn_guard_reason`, `entry: {}`, and zero `get_entry()` calls; returns OpenLineage blast radius, DP `epsilon_budget`, Log Analytics `_AllLogs` SQL, and DLP preview |
| `POST /api/tab5/ai-safety-ops` | Tab 5 — AI, Safety and AIOps | Runs Cloud DLP v2 strictly before Regional Model Armor (`modelarmor.<region>.rep.googleapis.com`), Context Set `lookupContext` payload, guarded 4-part `P.C.N.T` SQL, IAM Agent Identity (SPIFFE ID) + CAA `mTLS`/`DPoP` policy, Hosted MCP Fleet allowlist, and AIOps compaction/WAP rollback playbook |

## Security Headers and Guardrails

- **Loopback-Only Binding:** Hardcoded `STUDIO_HOST = "127.0.0.1"` with validated `LAKEHOUSE_STUDIO_PORT` (default `8092`).
- **HTTP Security Headers on Every Response:**
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: no-referrer`
  - `Cache-Control: no-store`
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- **Method, Body, Path, and Rate Controls:** Allows only `GET`, `POST`, and `HEAD` (`HTTP 405` otherwise), enforces a `64 KiB` `POST` body ceiling (`HTTP 413`), rejects raw or nested percent-encoded URL path traversal (`HTTP 404`), and applies a bounded LRU sliding-window per-client rate limiter (`600` requests / `60s`, max `256` tracked clients; configurable via `LAKEHOUSE_STUDIO_RATE_LIMIT_MAX`, `LAKEHOUSE_STUDIO_RATE_LIMIT_WINDOW_SEC`, and `LAKEHOUSE_STUDIO_RATE_LIMIT_MAX_CLIENTS`, returning `HTTP 429`).
- **Safe Frontend DOM and Feedback:** Uses vanilla JavaScript `createElement`, `textContent`, and `replaceChildren` exclusively, with semantic `<progress>` visualizations, auto-dismissing toast notifications, ARIA `role="status"` / `role="alert"` banners, and native `<dialog>` modals (zero raw HTML sinks and zero native browser blocking dialogs).
- **Production Note:** This console is designed for local loopback workshop exploration with stateless read-only JSON routes. Front any multi-user production deployment with Identity-Aware Proxy (IAP) or OAuth 2.0.

## License

Copyright 2026 Eri Santos (<https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/>) — Apache-2.0.
