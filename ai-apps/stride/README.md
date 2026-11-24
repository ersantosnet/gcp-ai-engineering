# Stride — Personal and Family Time-Budgeting PWA (`ai-apps/stride`)

**Stride** is a phone-first personal and family time-budgeting, consistency, quick-logging, and goal-measurement web application bound locally to `127.0.0.1:8086` (and `0.0.0.0:8080` on Google Cloud Run). It shows the real-time gap between planned and logged time, keeps daily logging to at most two taps, computes a reproducible `0`–`100` weighted discipline score from trailing logs, and ties daily effort directly to measured goal outcomes.

Stride keeps all clock math, budget validation, scoring, and privacy filtering server-side in a FastAPI Backend-for-Frontend (BFF) paired with a zero-build vanilla ES-module Progressive Web App (PWA). AI coach chat, home/vehicle maintenance radar, and account-less capability share links are explicit non-goals; calendar time-blocking uses stateless template links and `.ics` downloads with zero OAuth calendar scopes.

## System Architecture

Stride separates client rendering, BFF security enforcement, timezone-aware domain services, and dual tenant-scoped persistence across four layers:

```mermaid
flowchart TB
    subgraph Browser["1. Calm Daylight Phone-First PWA (No-Build ES Modules)"]
        Prototype["Static Clickable Prototype (/prototype.html)"]
        Shell["5-Tab Shell: Today, Plan, Goals, Family, Me + Quick-Log Sheet"]
        SW["Network-First Service Worker (/sw.js) + Web App Manifest"]
        Outbox["IndexedDB FIFO Offline Outbox (Idempotent Replay)"]
    end

    subgraph Security["2. Hardened FastAPI BFF Edge (127.0.0.1:8086 / Cloud Run :8080)"]
        Middleware["HardenedBFFMiddleware: Strict CSP, X-CSRF-Token, GET/POST Gate, Rate Limit"]
        OAuth["Google OAuth 2.0 Code + PKCE (S256), Nonce, Invite Gate, SHA-256 Sessions"]
        CronOIDC["Cloud Scheduler Bearer OIDC Verifier (POST /api/cron/window)"]
    end

    subgraph Domain["3. Timezone-Aware Effort, Scoring, Goals & Family Services"]
        ClockSvc["Injectable User-Timezone Clock (zoneinfo.ZoneInfo)"]
        EffortSvc["Quick-Log, 100% TimeBudget, Active-Window Pace, Rollups & Weekly Review"]
        ScoreSvc["7d/30d Consistency, Streak Freeze, 0-100 Discipline Score & ScoreEvent Ledger"]
        GoalFamSvc["Directional Goal Metrics, Owner-Scoped Privacy Sharing & Stateless Calendar"]
    end

    subgraph Storage["4. Dual 100%-Parity Tenant-Scoped Storage & Reminders"]
        Repo["StrideRepository (Explicit user_id Tenant Isolation — HTTP 404)"]
        SQLite["SQLiteRepository (Parameterized Local Dev & 14-Day Dev Seed)"]
        Firestore["FirestoreRepository (Cloud Firestore Subcollections in Production)"]
        Channels["Quiet-Hours VAPID Web Push (RFC 8291/8292) & TLS SMTP Email"]
    end

    Prototype --> Shell
    Shell --> SW
    Shell --> Outbox
    Shell -->|"Scheme Cookie + X-CSRF-Token"| Middleware
    Outbox -->|"FIFO Replay + idempotency_key"| Middleware
    Middleware --> OAuth
    Middleware --> EffortSvc
    Middleware --> ScoreSvc
    Middleware --> GoalFamSvc
    CronOIDC -->|"Verified OIDC JWT"| Channels
    EffortSvc --> ClockSvc
    ScoreSvc --> ClockSvc
    GoalFamSvc --> ClockSvc
    EffortSvc --> Repo
    ScoreSvc --> Repo
    GoalFamSvc --> Repo
    Channels --> Repo
    Repo --> SQLite
    Repo --> Firestore
```

### Directory Layout

```text
ai-apps/stride/
├── .env.example                 # Local development & production environment template
├── .python-version              # Pinned Python 3.12 runtime
├── pyproject.toml               # uv package metadata, FastAPI/Firestore/auth deps & pytest config
├── Dockerfile                   # Non-root Python 3.12 container image listening on :8080
├── deploy/
│   └── deploy_cloud_run.sh      # Automated Firestore, Cloud Run (min-instances=0) & OIDC Scheduler deploy
├── stride/
│   ├── config.py                # Immutable AppConfig & fail-close production secret resolver
│   ├── clock.py                 # Injectable timezone-aware Clock & deterministic FixedClock
│   ├── models.py                # Pydantic domain entities, 100%-sum TimeBudget & SharingSettings
│   ├── security.py              # HardenedBFFMiddleware, PKCE/OIDC verifiers, CSRF, CSP & rate limiter
│   ├── deps.py                  # FastAPI request dependencies & authenticated user resolution
│   ├── main.py                  # Dynamic create_app() BFF factory & 127.0.0.1:8086 entrypoint
│   ├── seed.py                  # 14-day sample household seed (APP_ENV=development & empty DB only)
│   ├── storage/                 # StrideRepository ABC, SQLiteRepository & FirestoreRepository
│   ├── services/                # logging, budget, consistency, scoring, goals, family, reminders, calendar
│   └── api/                     # auth, today, plan, goals, family, me & cron HTTP JSON routers
├── static/
│   ├── index.html               # 5-tab installable PWA shell + top-bar '?' Help entry (zero inline scripts/styles)
│   ├── prototype.html           # Standalone zero-backend interactive Calm Daylight prototype
│   ├── manifest.webmanifest     # Standalone PWA manifest & 192/512/apple-touch icons
│   ├── sw.js                    # stride-pwa-v3 network-first Service Worker (.mp4 & HTTP Range passthrough)
│   ├── media/                   # Self-hosted 30s 9:16 H.264/AAC MP4, 8-bit RGBA poster PNG & English WebVTT captions
│   ├── css/                     # tokens.css (Calm Daylight light/dark), base.css, components.css, views.css
│   └── js/                      # ES-module router, store, Help Center (views/help.js, data/help_articles.js, ui/tooltip.js), charts & Node tests
├── video/
│   ├── stride_explainer_30s.html # Canonical 1080x1920 (9:16) 30s HyperFrames + GSAP 3.14.2 6-scene composition
│   ├── synthesize_soundtrack.py # Python 3.12 stdlib 30s 112 BPM (-11.5 dBFS) procedural instrumental + UI chimes WAV builder
│   └── render_hyperframes.mjs   # Headless Chromium CDP 900-frame 30fps renderer + FFmpeg fast-start MP4/RGBA poster muxer
├── tests/                       # Unit, dual-repository parity, auth/security & static security/WCAG scan tests
└── e2e_tests/                   # Opaque-box Tier 1–4 E2E test suites across SQLite & FakeFirestore
```

## Calm Daylight PWA

Stride implements **Mockup A: Calm Daylight** in [`static/css/tokens.css`](static/css/tokens.css) as a no-build vanilla HTML/CSS/JS ES-module PWA:

- **Theme Tokens & Accessibility**: Warm alabaster light canvas (`#F7F6F2`) and full dark theme with one distinct color per category, `tabular-nums` numeric alignment, verified WCAG 2.1 AA `>= 4.5:1` foreground/background contrast across all three theme palettes, `>= 44x44` px interactive tap targets, and zero horizontal overflow across `375px`, `390px`, `768px`, and `1200px` viewports.
- **Standalone Clickable Prototype**: [`static/prototype.html`](static/prototype.html) (`GET /prototype.html`) previews the `Today` screen, five-tab navigation, `+` quick-log sheet, habit cues/stacks/votes/cheers, theme switcher, and completion celebration with zero backend dependency.
- **Five-Tab Shell & Unobstructed `+` Quick-Log Sheet**: Bottom navigation across `Today`, `Plan`, `Goals`, `Family`, and `Me` with safe-area padding so the `+` log trigger never overlaps card content.
- **At-Most-Two-Tap Logging & Habit-Building Mechanics**: Supports editable duration quick increments (`+15`, `+30`, `+60` min), count logging, `Done` check-ins (`yes_no`), mobile-visible `2-min: <step>` bad-day minimum versions (`outcome="minimum"` preserving streaks and rescuing *Never miss twice* into *Chain rescued*), optional cue anchors (`cue_time`, `cue_location`), cycle-validated habit stacking (`stack_after_activity_id`) with 1-tap `Next: <stacked>` toast prompts, reward bundling, `avoid`-habit `friction_plan` swaps and `X/Y kept` ratios, full-history `1/day` positive-effort identity votes (`Vote #N` with immediate `undo` reversal), 5-state `GoalMomentumSignal` (*Plateau of Latent Potential*), 4-tile Sunday Review digest and `<= 3` 1-tap Goldilocks target resize suggestions, 30-day SVG chain grid on `Me`, and 1-tap privacy-gated household cheers (`POST /api/family/cheers`).
- **Copy Tones & Motion-Safe Encouragement**: Selectable `supportive`, `balanced`, and `direct` copy tones keep every underlying metric identical while adapting prose; canvas confetti and user-gesture Web Audio chimes honor `prefers-reduced-motion` and user sound/motion preferences.
- **Offline Outbox with Idempotent Replay**: `manifest.webmanifest`, network-first `sw.js`, and IndexedDB FIFO queue (`static/js/outbox.js`) buffer offline logs and replay them in order upon reconnect with server-side `(user_id, idempotency_key)` deduplication.
- **Safe DOM & SVG Construction**: Every DOM and SVG node is constructed via `document.createElement`, `document.createElementNS`, and `textContent`, enforcing zero `innerHTML`/`outerHTML`, zero tokens in `localStorage`/`sessionStorage`, zero blocking native browser dialogs (`alert`, `confirm`, `prompt`; destructive actions use custom `<dialog>` modals and inline/toast banners), and zero inline `<script>` or `style=""` attributes.

## Self-Serve Help and Video

Stride includes built-in self-serve onboarding that keeps the 5-tab Calm Daylight shell uncluttered:

- **Help Center (`Help & 30s Video Guide`)**: Opened from the top-bar `?` pill (`#help-open-btn` in both [`static/index.html`](static/index.html) and [`static/prototype.html`](static/prototype.html)) or the `Me` launcher card (`#me-open-help-btn`, `9 guides · 30s video`) without modifying the 5-tab bottom bar (`← Back` returns to the active tab). [`static/js/views/help.js`](static/js/views/help.js) and [`static/js/data/help_articles.js`](static/js/data/help_articles.js) provide instant keyword search, category filter chips, 9 collapsible `<details>` guides (including `habit-playbook`, each with a one-line *Why it matters*, numbered *How to use it* steps, and a *Formula / Example* box matching the backend rules), and a portrait `9:16` `<video id="stride-help-video" controls playsinline preload="metadata">` player wired to [`static/media/stride-overview-30s.mp4`](static/media/stride-overview-30s.mp4), [`static/media/stride-overview-poster.png`](static/media/stride-overview-poster.png), default English captions ([`static/media/stride-overview-30s.vtt`](static/media/stride-overview-30s.vtt)), and 6 chapter-seek chips (`0:00` to `0:26`).
- **12 Contextual `?` Popovers ([`static/js/ui/tooltip.js`](static/js/ui/tooltip.js))**: Accessible `44x44` px `?` triggers (`18x18` px muted glyph) mount exclusively on the 12 non-obvious mechanics (`13` UI mounts total: `discipline-score`, `pace-and-catch-up`, `hard-task-timer`, and `quick-logging` on `Today` plus `quick-logging` in the `+` sheet; `capacity-strip`, `master-time-budget`, `cue-stack-and-swap`, and `sunday-weekly-review` on `Plan`; `outcome-metrics` and `identity-and-plateau` on `Goals`; `task-requests` on `Family`; and `points-freezes-sharing` on `Me`), with zero `?` icons on obvious controls (`+15m`, `+30m`, `+60m`, `Done`, `Add task`, tab labels, `<summary>`, or theme switch). Popovers support desktop hover/focus preview, mobile tap toggle, `Escape` and outside-tap dismissal, CSS modifier-class viewport clamping at `375px` with zero inline `style` mutations, and `Read full guide →` deep-linking that opens Help and auto-expands the target article.
- **Reproducible `1080x1920` (`9:16`) HyperFrames Video Pipeline ([`video/`](video/))**: [`video/stride_explainer_30s.html`](video/stride_explainer_30s.html) defines the 6-scene `30.0s` HyperFrames composition, [`video/synthesize_soundtrack.py`](video/synthesize_soundtrack.py) synthesizes the deterministic `30.0s` `112 BPM` (`-11.5 dBFS`) upbeat instrumental soundtrack and scene chimes using the Python `3.12` standard library, and [`video/render_hyperframes.mjs`](video/render_hyperframes.mjs) captures `900` frames at `30` fps over headless Chromium CDP and muxes the fast-start H.264 (`yuv420p`) + AAC MP4 (`< 5 MB`) and 8-bit RGBA poster PNG via `ffmpeg`:
  ```bash
  uv run --no-sync --directory ai-apps/stride python video/synthesize_soundtrack.py --output /tmp/stride-soundtrack.wav
  node ai-apps/stride/video/render_hyperframes.mjs --wav /tmp/stride-soundtrack.wav
  ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,pix_fmt ai-apps/stride/static/media/stride-overview-30s.mp4
  ```

## Time Budget and Scoring

All time-budget math, consistency windows, and point caps execute deterministically against the user's IANA timezone (`zoneinfo.ZoneInfo`):

- **Categories & `100%`-Sum Daily `TimeBudget`**: Every `Activity`, `Task`, and append-only `TimeEntry` requires a user-defined `category_id` (`HTTP 422` if missing). First sign-in seeds four categories (`Core work` `40%`, `Housekeeping` `30%`, `Self-improvement` `20%`, `Other` `10%`) with `tracked_hours_per_day = 10.0` (`600` min/day); budget updates not summing to `100%` return `HTTP 422`.
- **Real-Time Active-Window Pace & Catch-Up Step**: Tracks elapsed pace inside the user's active window (`07:00`–`22:00` default: `0%` at `07:00`, `50%` at `14:30`, `100%` at `22:00`) and names one concrete catch-up step from the category with the largest deficit.
- **5-Period Plan-vs-Actual, Rollups, Capacity Strip & Weekly Review**: Renders planned vs logged minutes plus an explicit unlogged-time bar across `today`, `this_week`, `last_7_days`, `this_month`, and `last_30_days`, backed by transactional per-day `DailyRollup` rows, a Monday–Sunday capacity strip flagging overloaded days (`committed_minutes > budget_minutes`), a 4-tile 7-day review digest with `<= 3` Goldilocks resize suggestions, and a 5-minute Sunday weekly review (`POST /api/plan/weekly-review`).
- **Trailing 7d/30d Consistency, Streak Freeze & `0`–`100` Discipline Score**: Computes `days_met / days_due` excluding pre-creation days on young (`< 7d`) activities and non-scheduled weekdays, bridges single missed due days when a streak freeze is available, and calculates a reproducible `0`–`100` weighted discipline score (weighted by daily target minutes for duration activities and `15` minutes for check-style `count`, `yes_no`, and `avoid` activities, with the exact formula terms exposed in `formula_display`).
- **Append-Only `ScoreEvent` Ledger & Honesty Rules**: Awards `1` pt/min capped at the daily activity target, `10` pts per completed task, `20` pts when all due daily activities are met, and `2x` points on one daily hard task (tracking `carry_over_count` and the 10-minute timestamp start timer), driving monotonic levels and 7 personal records. Entries backdated `1` day (`yesterday`) set `logged_late=true` and earn points; entries backdated `2` days set `logged_late=true` and earn `0` points; entries backdated `3+` days or in the future return `HTTP 422`. Postponing a task or declining a family request requires one of five reason codes (`avoiding_discomfort`, `distracted`, `underestimated_time`, `low_energy`, `real_emergency`) and surfaces a `100%`-sum breakdown in `Me`.

## Local Quickstart

Stride runs locally on `127.0.0.1:8086` (automatically port-forwarded by VS Code Remote SSH) using `uv` and Python `3.12`:

1. **Install dependencies into `ai-apps/stride/.venv`**:
   ```bash
   uv sync --directory ai-apps/stride
   ```
2. **Create a local `.env` from [`.env.example`](.env.example)** (optional — defaults bind `127.0.0.1:8086` with `APP_ENV=development`, `LOCAL_DEV_AUTH=true`, and SQLite):
   ```bash
   cp ai-apps/stride/.env.example ai-apps/stride/.env
   ```
   When `APP_ENV=development` and the database has zero users, Stride seeds a 14-day two-member sample household on startup and enables the local persona switcher (`POST /api/auth/dev-login`) so you can explore every tab without configuring live Google OAuth credentials.
3. **Launch the FastAPI BFF and Calm Daylight PWA on `127.0.0.1:8086`**:
   ```bash
   uv run --directory ai-apps/stride python -m stride.main
   ```
   Open `http://localhost:8086` for the full application, `http://localhost:8086/prototype.html` for the standalone static prototype, or `http://127.0.0.1:8086/api/health` for the JSON health check.

## Dual Storage Backends

Stride defines an abstract tenant-scoped `StrideRepository` (`stride/storage/base.py`) with two behavioral-parity implementations verified against a shared parametrized test suite:

| Storage Backend | Module & Configuration | Primary Use Case & Tenant Isolation |
| :--- | :--- | :--- |
| **SQLite** | `SQLiteRepository` (`stride/storage/sqlite_repo.py`), `STORAGE_BACKEND=sqlite`, `SQLITE_DB_PATH=stride_dev.db` (or `:memory:`) | Zero-setup local development, 14-day dev household seed, and fast unit/E2E tests using thread-safe parameterized SQL and atomic `(user_id, idempotency_key)` deduplication. |
| **Cloud Firestore** | `FirestoreRepository` (`stride/storage/firestore_repo.py`), `STORAGE_BACKEND=firestore`, `FIRESTORE_COLLECTION_PREFIX=stride_prod`, `GOOGLE_CLOUD_PROJECT` | Scale-to-zero Cloud Run production persistence in Firestore Native Mode subcollections (and offline parity testing via an injectable `FakeFirestoreClient`). |

Every tenant-owned read, mutation, undo, export, and cascading account deletion requires an explicit `user_id`; cross-tenant resource IDs resolve to `None` and return `HTTP 404`.

## Security Model

`stride/security.py`, `stride/api/auth.py`, and `stride/api/cron.py` enforce defense-in-depth across authentication, sessions, browser headers, and background cron endpoints:

- **Google OAuth 2.0 Authorization-Code Flow + PKCE (`S256`) + Invite Gate**: `GET /api/auth/google/start` and `GET /api/auth/google/callback` request only `openid email profile` scopes, persist short-lived `OAuthPendingState` records, verify `state` (`HTTP 400` on mismatch or replay), validate PKCE `code_verifier` and ID-token `aud`, `iss`, `exp`, `nonce`, and `email_verified` claims (`HTTP 401` on failure), and enforce invite-only account access via `BOOTSTRAP_ADMIN_EMAILS` or a pending `HouseholdInvitation` (`HTTP 403` for uninvited emails). `LOCAL_DEV_AUTH` is unconditionally disabled when `APP_ENV=production`.
- **SHA-256 Persisted Sessions & Scheme-Aware Cookies**: 30-day rolling sessions store only SHA-256 token digests (`session_hash`) in the repository. Cookies use `stride_session` (`HttpOnly`, `SameSite=Lax`) over local HTTP and `__Host-stride_session` (`Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, no `Domain`) over HTTPS or `X-Forwarded-Proto: https`. `UserPublic` responses mask raw emails (`email_masked`).
- **CSRF, HTTP Method Gate, Rate Limiting & Fail-Close Secrets**: `HardenedBFFMiddleware` allows only `GET`, `POST`, and `OPTIONS` (`HTTP 405` otherwise), sets `Cache-Control: no-store` on `/api/*`, enforces session-bound `X-CSRF-Token` headers on all state-changing `POST` endpoints (`HTTP 401` when unauthenticated, `HTTP 403` when missing/invalid), applies sliding-window IP rate limiting (`HTTP 429`), and fails closed at startup in `APP_ENV=production` if `SESSION_SECRET_KEY` or `CSRF_SECRET_KEY` is missing, shorter than `16` characters, or set to a template placeholder.
- **Strict Content Security Policy (CSP) & OIDC Cron Auth**: Every response carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and a strict CSP (`default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self' data:; img-src 'self' data:; media-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self' https://accounts.google.com`) with zero `unsafe-inline`, zero `unsafe-eval`, and zero external runtime CDNs (while `static/sw.js` `stride-pwa-v3` precaches the shell, poster PNG, and WebVTT captions and passes `.mp4` / HTTP `Range` streaming requests directly to the network). `POST /api/cron/{window}` (`morning`, `midday`, `evening`) verifies Cloud Scheduler `Authorization: Bearer` OIDC JWTs against `CRON_OIDC_AUDIENCE` and `CRON_SERVICE_ACCOUNT_EMAIL` (`HTTP 401` when missing or invalid).

## Privacy-Scoped Households

The `Family` tab (`stride/services/family_service.py`, `stride/api/family.py`) enables household coordination without exposing personal journals or body metrics:

- **Households, Admin Invites, `TaskRequest` Inbox & 1-Tap `HouseholdCheer`s**: Users can create a `Household` (`admin` role), invite members by normalized email (`POST /api/family/invitations`, `HTTP 403` for non-admins), send `TaskRequest` items within the same household (`HTTP 403` across non-members), and send idempotent `1/day/pair` preset cheers (`POST /api/family/cheers` with 4 enum codes, omitting `can_cheer`/`cheered_today` on self and locked-down members). Only the recipient can decide on task requests (`POST /api/family/requests/{request_id}/decide`): `accept` requires a recipient `category_id` (`HTTP 422` if omitted) and spawns a linked `Task`, `decline` requires a valid `PostponeReasonCode` (`HTTP 422` if omitted), and `counter_propose` records `counter_proposed_date`. Senders see `sender_status` (`pending`, `scheduled`, `done`, `overdue`) while recipients see their own `my_on_time_rate_pct`.
- **Owner-Controlled `SharingSettings` Filter**: When rendering other household members in `GET /api/family`, Stride shares only default summary signals (`points`, `streaks`, `plan_vs_actual_summary`, `sent_task_status`) and omits `measurements`, `task_titles`, `time_entries`, `discipline_score`, and `postpone_reasons` keys completely unless that member explicitly opts in per field via `POST /api/me/settings`.
- **Self-Service Export & Account Erasure**: `GET /api/me/export` returns the caller's complete tenant JSON bundle (including `sent_household_cheers` and `received_household_cheers`), and `POST /api/me/delete-account` (`{"confirm": "DELETE"}`) cascades deletion across the user's tenant records, household cheers, push subscriptions, and active sessions.

## Goals and Reminders

Goals tie daily effort directly to outcome measurements while keeping reminders respectful of user quiet hours:

- **Goals Linked to Effort, Identity Votes & Directional Metrics**: `Goal` objectives (`title`, `why`, `target_date`, optional `identity_statement`) link directly to effort and `avoid` activities so consistency, full-history `1/day` identity votes, and 5-state `GoalMomentumSignal` (*Plateau of Latent Potential*) appear alongside outcome trends. Each `Metric` supports `increase` or `decrease` direction, `baseline`, `target`, optional `[min_valid, max_valid]` bounds (`HTTP 422` on non-numeric or out-of-range measurements), four check-in cadences (`daily`, `weekly`, `every_two_weeks`, `monthly`) surfacing due prompts on `Today`, nearest-integer progress percentages (for example, `74.0` down to `71.2` toward `68.0` yields `47%`), and client-side SVG `Measurement` trend charts.
- **Quiet-Hours VAPID Web Push & SMTP Email Reminders**: `POST /api/cron/{window}` dispatches `morning`, `midday`, and `evening` reminders over RFC 8291 / RFC 8292 VAPID Web Push (`cryptography`, `joserfc`, `httpx`) and TLS SMTP (`smtplib`), prioritizing `at_risk_of_miss_twice` habits in evening nudges while suppressing delivery whenever the user's timezone-local clock falls inside their configured quiet hours (including midnight-wrapping windows such as `22:00`–`07:00`).
- **Stateless Calendar Time-Blocking**: `GET /api/calendar/link` generates pre-filled `https://calendar.google.com/calendar/render?action=TEMPLATE` URLs and `GET /api/calendar/ics` serves RFC 5545 `text/calendar` `.ics` downloads for tasks, activities (pre-filling `cue_time` when set), or custom blocks without requesting Google Calendar OAuth scopes.

## Cloud Run Deployment

Stride packages into a non-root Python `3.12` container via [`Dockerfile`](Dockerfile) (port `8080`) and deploys to scale-to-zero Cloud Run + Cloud Firestore + Cloud Scheduler via [`deploy/deploy_cloud_run.sh`](deploy/deploy_cloud_run.sh).

### Environment Variables

`stride/config.py` (`AppConfig`) switches cleanly from zero-setup local SQLite defaults to fail-close Secret Manager and Firestore settings in `APP_ENV=production`:

| Variable | Local Default | Production (`APP_ENV=production`) |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | `production` (disables dev seed & `dev-login`, enforces fail-close secrets) |
| `WEB_UI_HOST` / `WEB_UI_PORT` | `127.0.0.1` / `8086` | `0.0.0.0` / `8080` (injected via `PORT` in Cloud Run) |
| `LOCAL_DEV_AUTH` | `true` | `false` |
| `STORAGE_BACKEND` | `sqlite` | `firestore` (`GOOGLE_CLOUD_PROJECT`, `FIRESTORE_COLLECTION_PREFIX`) |
| `SESSION_SECRET_KEY` / `CSRF_SECRET_KEY` | Ephemeral CSPRNG | Required `>= 16`-char secrets mounted from Secret Manager |
| `GOOGLE_OAUTH_CLIENT_ID` / `SECRET` | Placeholder | Web OAuth 2.0 Client ID, Secret & HTTPS `/api/auth/google/callback` URI |
| `BOOTSTRAP_ADMIN_EMAILS` | `ana@example.com,eri@example.com` | Comma-separated initial household admin email allow-list |
| `CRON_OIDC_AUDIENCE` / `CRON_SERVICE_ACCOUNT_EMAIL` | Example URL / SA | Cloud Run service URL & dedicated Cloud Scheduler OIDC service account |
| `ENABLE_WEB_PUSH` / `ENABLE_SMTP_EMAIL` | `false` | Optional `true` with `VAPID_*` keys and `SMTP_*` credentials |

### Automated Deployment Script

Export your personal GCP project ID, OAuth client credentials, and bootstrap admin email list, then run `deploy/deploy_cloud_run.sh` from `ai-apps/stride/`:

```bash
cd ai-apps/stride
export GOOGLE_CLOUD_PROJECT="my-personal-gcp-project"
export GOOGLE_CLOUD_LOCATION="us-central1"
export BOOTSTRAP_ADMIN_EMAILS="you@example.com"
export GOOGLE_OAUTH_CLIENT_ID="1234567890-abc.apps.googleusercontent.com"
export GOOGLE_OAUTH_CLIENT_SECRET="your-oauth-client-secret"
bash deploy/deploy_cloud_run.sh
```

The script enables required Cloud Run, Cloud Build, Artifact Registry, Firestore, Secret Manager, Cloud Scheduler, and IAM APIs, provisions least-privilege `stride-runtime` and `stride-scheduler` service accounts, ensures a Native Mode Firestore database exists, stores `SESSION_SECRET_KEY`, `CSRF_SECRET_KEY`, and `GOOGLE_OAUTH_CLIENT_SECRET` in Secret Manager, deploys the non-root container with `--min-instances=0 --max-instances=2`, and configures the `morning`, `midday`, and `evening` OIDC-authenticated Cloud Scheduler jobs targeting `POST /api/cron/{window}`.

## Automated Tests

Run the backend, frontend, and repository hygiene suites from the repository root:

```bash
# 1. Backend unit, dual-storage parity (SQLite + FakeFirestore), auth/security & static WCAG/DOM scan
uv run --directory ai-apps/stride pytest -v

# 2. Tier 1–5 E2E & adversarial suite across SQLite & FakeFirestore (incl. habit-building, Help & 30s Video Guide)
uv run --directory ai-apps/stride pytest e2e_tests -v

# 3. Frontend ES-module Node.js tests (habit-building, formatting, DOM/SVG charts, Help Center & 12 '?' popovers, 10-min timer & FIFO outbox)
node --test "ai-apps/stride/static/js/tests/*.test.mjs"

# 4. Repository Markdown, relative links & public-boundary guards
python3 tools/check_markdown.py ai-apps/stride/README.md ai-apps/README.md README.md
python3 tools/check_links.py --relative-only ai-apps/stride/README.md ai-apps/README.md README.md
python3 learning/shared/tools/check_links.py ai-apps/stride/README.md ai-apps/README.md README.md
uv run --no-sync --project tools pytest tests/test_repo_boundary.py -v
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](../../LICENSE) (`Apache-2.0`). See [`../README.md`](../README.md) for the `ai-apps/` catalog.

```text
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
SPDX-License-Identifier: Apache-2.0
```
