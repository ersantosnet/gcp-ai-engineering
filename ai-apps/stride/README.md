# Stride — Goal Execution, Consistency & Selective Accountability PWA (`ai-apps/stride`)

**Stride** is a phone-first goal-execution, habit-consistency, and selective-accountability web application bound locally to `127.0.0.1:8086` (and `0.0.0.0:8080` on Google Cloud Run). Instead of forcing waking hours into a rigid daily clock, Stride helps users break mid- and long-term ambitions into staged phases, up to 5 outcome or cumulative measures per objective, flexible habit frequencies, and scheduled Checkpoints that directly answer: *"Am I doing the plan, and is the plan working?"*

Stride keeps scheduling math, adherence grading, 2×2 execution-vs-outcome diagnostics, and per-objective privacy filtering server-side in a FastAPI Backend-for-Frontend (BFF) paired with a zero-build vanilla ES-module Progressive Web App (PWA). An optional single-shot Vertex AI plan drafter sits behind `ENABLE_AI_PLANNER=false` (`ARG INSTALL_AI=false` in [`Dockerfile`](Dockerfile)), while stateless calendar links and `.ics` downloads require zero Google Calendar OAuth scopes.

## System Architecture

Stride separates client rendering, BFF security enforcement, timezone-aware planning and diagnostic services, and dual tenant-scoped storage across four layers:

```mermaid
flowchart TB
    subgraph Browser["1. Calm Daylight Phone-First PWA (No-Build ES Modules)"]
        Shell["5-Tab Shell: Today, Objectives, +, Check-ins, Family, Me"]
        Wizards["5-Step Objective Architect, 4-Step Checkpoint Modal & Help Center (help.js)"]
        SW["Network-First Service Worker (/sw.js, stride-pwa-v4, 31 precached assets)"]
        Outbox["IndexedDB FIFO Offline Outbox (Idempotent Replay)"]
    end

    subgraph Security["2. Hardened FastAPI BFF Edge (127.0.0.1:8086 / Cloud Run :8080)"]
        Middleware["HardenedBFFMiddleware: Strict CSP (media-src 'self'), X-CSRF-Token, GET/POST Gate, Rate Limit"]
        OAuth["Google OAuth 2.0 Code + PKCE (S256), Nonce, Invite Gate, SHA-256 Sessions"]
        CronOIDC["Cloud Scheduler Bearer OIDC Verifier (POST /api/cron/window)"]
    end

    subgraph Domain["3. Goal Execution, Phasing, Scoring & Diagnostic Services"]
        ClockSvc["Injectable User-Timezone Clock (zoneinfo.ZoneInfo)"]
        PlanSvc["Objectives, Multi-Stage GoalPhase, FrequencyRule, 6 Starter Blueprints & Optional Gemini Drafter"]
        ExecSvc["Flexible Frequencies, Urgency, Today Execution Reality, 7-Day Recovery & 0-100 Discipline Score"]
        DiagSvc["Checkpoints, 2x2 Diagnosis, Piecewise Expected Pace, OLS ETA & Selective Family Privacy"]
    end

    subgraph Storage["4. Dual 100%-Parity Tenant-Scoped Storage & Reminders"]
        Repo["StrideRepository (Explicit user_id Tenant Isolation — HTTP 404)"]
        SQLite["SQLiteRepository (Parameterized Local Dev & 14-Day Dev Seed)"]
        Firestore["FirestoreRepository (Cloud Firestore Subcollections in Production)"]
        Channels["Quiet-Hours VAPID Web Push, TLS SMTP Email & Sunday Accountability Digest"]
    end

    Shell --> SW
    Shell --> Wizards
    Shell --> Outbox
    Shell -->|"Scheme Cookie + X-CSRF-Token"| Middleware
    Outbox -->|"FIFO Replay + idempotency_key"| Middleware
    Middleware --> OAuth
    Middleware --> PlanSvc
    Middleware --> ExecSvc
    Middleware --> DiagSvc
    CronOIDC -->|"Verified OIDC JWT"| Channels
    PlanSvc --> ClockSvc
    ExecSvc --> ClockSvc
    DiagSvc --> ClockSvc
    PlanSvc --> Repo
    ExecSvc --> Repo
    DiagSvc --> Repo
    Channels --> Repo
    Repo --> SQLite
    Repo --> Firestore
```

### Directory Layout

```text
ai-apps/stride/
├── .env.example                 # Local dev & production env template (incl. AI planner & diagnostic flags)
├── .python-version              # Pinned Python 3.12 runtime
├── pyproject.toml               # uv metadata, FastAPI/Firestore/auth deps & optional [project.optional-dependencies].ai
├── Dockerfile                   # Non-root Python 3.12 container (:8080, ARG INSTALL_AI=false)
├── deploy/
│   └── deploy_cloud_run.sh      # Automated Firestore, Cloud Run (min-instances=0) & OIDC Scheduler deploy
├── stride/
│   ├── config.py                # Immutable AppConfig, diagnostic cutoffs, Vertex AI planner flags & fail-close secrets
│   ├── clock.py                 # Injectable timezone-aware Clock & deterministic FixedClock
│   ├── models.py                # Goal, GoalPhase, FrequencyRule, Checkpoint, Metric, RecoveryReset & SharingSettings
│   ├── security.py              # HardenedBFFMiddleware, PKCE/OIDC verifiers, CSRF, CSP & rate limiter
│   ├── deps.py                  # FastAPI request dependencies & authenticated user resolution
│   ├── main.py                  # Dynamic create_app() BFF factory & 127.0.0.1:8086 entrypoint
│   ├── seed.py                  # 14-day two-member sample household seed (APP_ENV=development & empty DB only)
│   ├── storage/                 # StrideRepository ABC, SQLiteRepository & FirestoreRepository
│   ├── services/                # logging, consistency, scoring, goals, schedule, diagnostics, blueprints, ai_planner, family, reminders, calendar
│   └── api/                     # auth, today, goals, checkins, family, me & cron HTTP JSON routers
├── static/
│   ├── index.html               # 5-tab installable PWA shell + top-bar '?' Help entry (zero inline scripts/styles)
│   ├── manifest.webmanifest     # Standalone PWA manifest & 192/512/apple-touch icons
│   ├── sw.js                    # stride-pwa-v4 network-first Service Worker (31 precached shell assets, /api/* bypass)
│   ├── css/                     # tokens.css (Calm Daylight light/dark), base.css, components.css, views.css
│   └── js/                      # ES-module router, store, views (today, goals, wizard, checkins, checkpoint, family, me, help), ui/tooltip.js & Node tests
├── tests/                       # Unit, dual-repository parity, auth/security & static security/WCAG scan tests
└── e2e_tests/                   # Opaque-box Tier 1–5 E2E & Chromium mobile tests across SQLite & FakeFirestore
```

## Calm Daylight PWA & Five-Tab Workflow

Stride implements **Calm Daylight** in [`static/css/tokens.css`](static/css/tokens.css) as a no-build vanilla HTML/CSS/JS ES-module PWA:

- **Theme Tokens & Accessibility**: Warm alabaster light canvas (`#F7F6F2`) and full dark theme, `tabular-nums` numeric alignment, WCAG 2.1 AA `>= 4.5:1` foreground/background contrast, `>= 44x44` px interactive tap targets, and zero horizontal overflow at `375px` and `1200px` viewports.
- **Five-Tab Navigation Shell (`Today · Objectives · + · Check-ins · Family · Me`)**: Bottom navigation across `Today`, `Objectives`, `Check-ins`, `Family`, and `Me`, plus the central `+` Quick-Log sheet (`ui/sheet.js`) with safe-area padding so interactive triggers never overlap card content.
- **Today Execution Focus**: Surfaces **Weekly execution reality** (`Done`, `2-min`, `Missed`, `Left` always displayed separately alongside an SVG execution bar and one *Next Best Action*), today's due vs. non-due habits ranked with 6 urgency chips (`Due today`, `Must do today`, `Behind window`, `Flexible open`, `Done for window`, `Not due`), scheduled Check-in banners, 1–2 tap habit logging, bad-day `2-min` rescues (`0.5` adherence weight normally, `1.0` during active 7-day Recovery Reset, `1.0` for streaks), up to 3 `If-Then` obstacle plans surfaced on at-risk habits, Daily Hard Task (`2x` 20-pt cap + timestamp 10-min sprint timer), and zero evening habit close-out pop-ups.
- **Objectives (`Goals`), Phases, 6 Blueprints & 5-Step Wizard**: [`static/js/views/wizard.js`](static/js/views/wizard.js) guides users from Objective + Target Date + Visibility (`private` default or `household`) -> Up to 5 Measures (`number`, `duration_sec`, `ordinal`, `milestone`, or `cumulative` auto-summed from linked habits) -> Up to 8 Non-Overlapping Date-Driven `GoalPhase` stages (including Taper support and 1-tap *Extend Current Phase*) -> Plan of Habits & Milestone Tasks (`fixed_days`, `times_per_week`, `every_n_days`, `times_per_month`) -> Review with `If-Then` plans and soft Weekly Commitment bar. Six vetted starter blueprints cover Weight Loss, Eating Better, Gym Habit, Marathon Training, Learning a Profession, and Learning a Language. Optional AI plan drafting (`POST /api/goals/ai-draft`) activates only when `ENABLE_AI_PLANNER=true`.
- **Check-ins (`checkins.js` & `checkpoint.js`)**: Hosts due objective Checkpoints with a 4-step modal (Record Measures, Execution Audit & Weekday Miss Hotspots, 2×2 Execution-vs-Outcome Verdict across 8 diagnostic states + OLS projected ETA, and 1-tap Plan Adjustments with `+15` bonus points), **7-Day Recovery Resets**, penalty-free objective Pause/Resume, **Weekly Commitment** summary bar, Sunday 5-minute Weekly Review + Goldilocks resize calibration, and optional flexible-habit weekday placement (`planned_week_days`).
- **Offline Outbox & Safe DOM Construction**: `manifest.webmanifest`, `sw.js` (`stride-pwa-v4`, 31 precache entries), and IndexedDB FIFO queue (`static/js/outbox.js`) replay offline logs in order with `(user_id, idempotency_key)` deduplication. Every DOM and SVG element uses `document.createElement` / `createElementNS` and `textContent` (zero `innerHTML`, zero `localStorage` tokens, zero `window.alert`/`confirm`/`prompt`).

## Help Center and Contextual Popovers

Stride includes built-in self-serve guidance tailored to the goal-execution UX (`static/js/views/help.js`):

- **Searchable Text-Only Help Center (`Help Center`)**: Opened from the top-bar `?` pill (`#help-open-btn` in [`static/index.html`](static/index.html)) or the `Me` launcher card (`#me-open-help-btn`, `9 guides`) while keeping the 5-tab bottom bar untouched (`← Back` returns to the active tab). [`static/js/views/help.js`](static/js/views/help.js) and [`static/js/data/help_articles.js`](static/js/data/help_articles.js) provide instant keyword search, 6 category chips, and 9 collapsible `<details>` guides, each with *Why it matters*, numbered *How to use it* steps, and a copyable *Formula / Example* box.
- **11 Contextual `?` Popover Topics Across 12 DOM Mounts ([`static/js/ui/tooltip.js`](static/js/ui/tooltip.js))**: Accessible `44x44` px `?` triggers mount only on non-obvious mechanics (`discipline-score`, `execution-reality`, `hard-task-timer`, and `quick-logging` on `Today` plus `quick-logging` in the `+` sheet; `objectives-and-phases` and `weekly-capacity` on `Objectives`; `checkpoints-and-diagnosis`, `if-then-and-recovery`, and `sunday-weekly-review` on `Check-ins`; `task-requests` on `Family`; and `points-freezes-sharing` on `Me`) with zero tooltips on obvious buttons or nav chrome. Popovers support desktop hover/focus preview, mobile tap toggle, `Escape` / outside-tap dismissal, CSS modifier clamping at `375px`, and `Read full guide →` deep-linking.

## Goal Execution Engine & Scoring Math

All dates, flexible windows, phase transitions, and point caps execute server-side in the user's IANA timezone (`zoneinfo.ZoneInfo`):

- **Soft Weekly Capacity Guardrail**: Optional `User.weekly_capacity_hours` (`1`–`112` h/wk, editable in `Me` or Check-ins) warns softly when `weekly_commitment_minutes()` exceeds capacity without ever blocking saves.
- **Flexible Frequencies & Anti-Cramming Caps**: Every habit receives an immutable effective-dated `FrequencyRule` history (`fixed_days`, `times_per_week`, `every_n_days`, `times_per_month`) so rule changes only affect future days. Each calendar day grants at most `1.0` credit, period credits cap at period target (with proportional `ceil` proration in the creation period), and Today highlights urgent flexible habits when remaining sessions equal or exceed remaining days.
- **Trailing 7d/30d Consistency & `0`–`100` Discipline Score**: Computes `days_met / days_due`, weights duration targets by minutes and check-style habits by `15m`, and displays formula terms transparently in `Today`.
- **Append-Only `ScoreEvent` Ledger & Honesty Rules**: Awards `1` pt/min capped at daily target, `+15` pts per `count`/`yes_no`/`avoid`/`checkpoint` completion, `+10` pts per task, `+20` pts cap (`2x`) on the Daily Hard Task, `+20` pts when all due habits are met (`250` pts/level), `+2` pt floor on `2-min` rescues, `-1d` late logs (`points`), `-2d` late logs (`0` pts), `HTTP 422` on `-3d`/future logs, and mandatory 5-reason tagging when postponing tasks or declining requests.

## Local Quickstart

Stride runs locally on `127.0.0.1:8086` (auto-forwarded by VS Code Remote SSH) using `uv` and Python `3.12`:

1. **Install dependencies into `ai-apps/stride/.venv`**:
   ```bash
   uv sync --directory ai-apps/stride
   ```
   (Optional Vertex AI drafter SDK for local testing: `uv sync --directory ai-apps/stride --extra ai`.)
2. **Create a local `.env` from [`.env.example`](.env.example)** (optional — defaults bind `127.0.0.1:8086` with `APP_ENV=development`, `LOCAL_DEV_AUTH=true`, `ENABLE_AI_PLANNER=false`, and SQLite):
   ```bash
   cp ai-apps/stride/.env.example ai-apps/stride/.env
   ```
   When `APP_ENV=development` and the database has zero users, Stride seeds a 14-day two-member sample household with staged objectives, checkpoints, Recovery Reset history, selective sharing defaults, and `dev-login` persona buttons (`Ana` and `Eri`).
3. **Launch the FastAPI BFF and Calm Daylight PWA on `127.0.0.1:8086`**:
   ```bash
   uv run --directory ai-apps/stride python -m stride.main
   ```
   Open `http://localhost:8086` for the application or `http://127.0.0.1:8086/api/health` for the JSON health check.

## Dual Storage Backends

Stride defines an abstract tenant-scoped `StrideRepository` (`stride/storage/base.py`) with two behavioral-parity implementations verified across a shared parametrized suite:

| Storage Backend | Module & Configuration | Primary Use Case & Tenant Isolation |
| :--- | :--- | :--- |
| **SQLite** | `SQLiteRepository` (`stride/storage/sqlite_repo.py`), `STORAGE_BACKEND=sqlite`, `SQLITE_DB_PATH=stride_dev.db` (or `:memory:`) | Zero-setup local development, 14-day dev household seed, and unit/E2E tests using parameterized SQL, atomic batch writes, and `(user_id, idempotency_key)` deduplication. |
| **Cloud Firestore** | `FirestoreRepository` (`stride/storage/firestore_repo.py`), `STORAGE_BACKEND=firestore`, `FIRESTORE_COLLECTION_PREFIX=stride_prod`, `GOOGLE_CLOUD_PROJECT` | Scale-to-zero Cloud Run production persistence in Firestore Native Mode subcollections (including objectives, phases, checkpoints, and AI usage caps) with injectable `FakeFirestoreClient` parity tests. |

## Security Model & Selective Accountability

`stride/security.py`, `stride/services/family_service.py`, `stride/services/ai_planner_service.py`, and `stride/api/` enforce defense-in-depth:

- **Google OAuth 2.0 PKCE (`S256`) + Invite Gate + SHA-256 Sessions**: Scopes limited to `openid email profile`, HMAC/state verification, PKCE verifier validation, email allow-listing via `BOOTSTRAP_ADMIN_EMAILS` or `HouseholdInvitation`, `HttpOnly` `__Host-stride_session` cookies over HTTPS, and zero `LOCAL_DEV_AUTH` in `APP_ENV=production`.
- **CSRF, HTTP Method Gate, Rate Limiting & Fail-Close Secrets**: `HardenedBFFMiddleware` enforces `GET`/`POST`/`OPTIONS` (`405` otherwise), `Cache-Control: no-store` on `/api/*`, session-bound `X-CSRF-Token` checks, IP rate limits, and startup secret validation in production.
- **Strict Content Security Policy (CSP) & OIDC Cron Auth**: Every response carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self' data:; img-src 'self' data:; media-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self' https://accounts.google.com`. `POST /api/cron/{window}` verifies Cloud Scheduler Bearer OIDC JWTs and dispatches quiet-hours VAPID Web Push, SMTP email reminders, and Sunday household accountability digests.
- **Per-Objective Privacy & Opt-In Household Accountability**: Every `Goal` defaults to `visibility="private"` (`share_measurements_with_household=false`). Private objectives never leave owner endpoints or enter `GET /api/family` or Sunday digests; shared household objectives expose phase, execution adherence %, verdict, and streak while gating numeric measurements separately behind `share_measurements_with_household`. Family retains admin invites, 6-code preset `HouseholdCheer`s (`1/day/pair`), and bilateral `TaskRequest` workflows (`accept`, `decline` with reason, `counter_propose`).
- **Fail-Closed Vertex AI Plan Drafter (`ENABLE_AI_PLANNER=false` default)**: In `APP_ENV=production`, AI drafting always binds `GOOGLE_GENAI_USE_VERTEXAI=true` with Application Default Credentials (`GEMINI_API_KEY` ignored), caps usage via `AiDraftUsage` (`AI_PLANNER_MAX_REQUESTS_PER_DAY`), validates strict JSON `GoalBreakdownDraft` schemas within timeout budgets, optionally screens prompts via Cloud Model Armor (`MODEL_ARMOR_TEMPLATE`), and falls back cleanly to static blueprints on error without ever persisting unreviewed drafts.
- **Self-Service Export & Cascading Erasure**: `GET /api/me/export` bundles all user objectives, phases, frequency rules, logs, checkpoints, cheers, and requests; `POST /api/me/delete-account` (`{"confirm": "DELETE"}`) cascades deletion across tenant records, cheers, push subscriptions, and sessions.

## Cloud Run Deployment

Stride packages into a non-root Python `3.12` container via [`Dockerfile`](Dockerfile) (`PORT=8080`, `ARG INSTALL_AI=false`) and deploys to scale-to-zero Cloud Run + Firestore + Cloud Scheduler via [`deploy/deploy_cloud_run.sh`](deploy/deploy_cloud_run.sh):

| Variable | Local Default | Production (`APP_ENV=production`) |
| :--- | :--- | :--- |
| `APP_ENV` / `LOCAL_DEV_AUTH` | `development` / `true` | `production` / `false` (disables dev seed & `dev-login`, enforces fail-close secrets) |
| `WEB_UI_HOST` / `WEB_UI_PORT` | `127.0.0.1` / `8086` | `0.0.0.0` / `8080` (via Cloud Run `PORT`) |
| `STORAGE_BACKEND` | `sqlite` | `firestore` (`GOOGLE_CLOUD_PROJECT`, `FIRESTORE_COLLECTION_PREFIX`) |
| `DIAG_ADHERENCE_CUTOFF_PCT` / `DIAG_ON_PACE_TOLERANCE_PCT` | `70` / `-10` | Configurable `2×2` Checkpoint diagnostic cutoffs |
| `ENABLE_AI_PLANNER` / `GOOGLE_GENAI_USE_VERTEXAI` | `false` / `false` | Optional `true` / `true` (`STRIDE_PLAN_MODEL`, ADC only, `MODEL_ARMOR_TEMPLATE` optional) |
| `ENABLE_WEB_PUSH` / `ENABLE_SMTP_EMAIL` | `false` / `false` | Optional `true` with VAPID / SMTP Secret Manager bindings |

Export your personal GCP project ID, OAuth client credentials, and bootstrap admin emails, then deploy from `ai-apps/stride/`:

```bash
cd ai-apps/stride
export GOOGLE_CLOUD_PROJECT="my-personal-gcp-project"
export GOOGLE_CLOUD_LOCATION="us-central1"
export BOOTSTRAP_ADMIN_EMAILS="you@example.com"
export GOOGLE_OAUTH_CLIENT_ID="1234567890-abc.apps.googleusercontent.com"
export GOOGLE_OAUTH_CLIENT_SECRET="your-oauth-client-secret"
# Optional: set ENABLE_AI_PLANNER=true (build image with --build-arg INSTALL_AI=true) to enable Vertex AI plan drafts
bash deploy/deploy_cloud_run.sh
```

## Automated Tests

Run the backend, E2E, frontend ES-module, and repository hygiene suites from the repository root:

```bash
# 1. Backend unit, dual-storage parity, auth/security & static WCAG/DOM scan
uv run --directory ai-apps/stride pytest tests -v

# 2. Full Tier 1–5 E2E & adversarial suite across SQLite & FakeFirestore
uv run --directory ai-apps/stride pytest e2e_tests -v

# 3. Frontend ES-module Node.js suites (wizard, check-ins, Help Center, 11 tooltip topics, timer & FIFO outbox)
node --test "ai-apps/stride/static/js/tests/*.test.mjs"

# 4. Repository Markdown, relative links & public-boundary guards
python3 tools/check_markdown.py ai-apps/stride/README.md ai-apps/README.md README.md
python3 tools/check_links.py --relative-only ai-apps/stride/README.md ai-apps/README.md README.md
uv run --no-sync --project tools pytest tests/test_repo_boundary.py -v
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](../../LICENSE) (`Apache-2.0`). See [`../README.md`](../README.md) for the `ai-apps/` catalog.

```text
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
SPDX-License-Identifier: Apache-2.0
```
