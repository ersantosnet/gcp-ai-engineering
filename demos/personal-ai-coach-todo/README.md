# 🧭 StrideAI — Personal AI Life Coach, Habit Builder & Collaborative Task Manager (`demos/personal-ai-coach-todo`)

> **Tags:** `#personal-ai-coach` `#habit-discipline` `#collaborative-tasks` `#cost-optimization` `#gcp-free-tier` `#context-caching` `#google-adk`  
> **Platform:** Google Agent Development Kit (`google-adk`) + Gemini 3.5 Flash-Lite / 3.8 Flash + Cloud Run (`min-instances=0`) + Cloud Firestore Native Mode  
> **Grounding:** Tier 1 NotebookLM **P1** (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825` — *Gemini Enterprise Agent Platform Guides, Runtime, Governance & MCP Reference*)

---

## 💡 Overview

**StrideAI** is a personal AI life coach, habit-discipline builder, recurring home/vehicle maintenance tracker, and collaborative task inbox application engineered for **effortless daily use on both desktop computers and mobile phones (Installable PWA)** while running on **Google Cloud Platform at near-zero cost (`~$0.08 – $0.40 / month`)**.

### Core Capabilities

1. **Actionable To-Do & Anti-Slippage Radar ("Nothing Falls Through the Cracks"):**
   - Connects daily errands and deep work to long-term **Life Goals** (with intrinsic *"Why It Matters"* motivation anchors).
   - Automatically detects repeatedly snoozed tasks (`snooze_count >= 3`) or overdue items and decomposes them into **three 10-minute starter micro-steps**.
2. **Habit Discipline Studio ("Never Miss Twice" & 2-Minute MVE Downshift):**
   - Tracks daily, weekday, and *N-times-per-week* habits (Gym/Fitness, Healthy Nutrition, Clean Home, Mindfulness).
   - Implements the **2-Minute Minimum Viable Effort (`MVE`)** button so users on low-energy days can log a 2-minute version (e.g., *"12-min walk + 15 air squats"* or *"2-min kitchen sink wipe"*) to keep their habit identity and streak chain alive without guilt spirals.
3. **Recurring Home, Vehicle & Health Maintenance Cadence Tracker:**
   - Tracks rolling maintenance intervals (HVAC MERV-13 filter every 90 days, car oil change & tire rotation every 180 days, dishwasher filter monthly, 6-month dental checkup).
   - Idempotently spawns actionable To-Do checklist tasks within `lead_time_days` of `next_due_date` and resets the rolling timer upon completion.
4. **Collaborative Task Approval Inbox & SHA-256 Capability Share Links:**
   - Partners, family members, or friends can propose tasks via authenticated peer lookup or a **revocable capability invite link** (`/api/v1/public/share/<token>/propose` backed by SHA-256 token hashes, expiration dates, and daily usage caps).
   - Incoming requests land in a `pending` **Approval Inbox** with an automated **Workload Conflict Summary**, never cluttering the owner's active list until they **Accept**, **Accept & Reschedule**, or **Decline Politely** (guarded by ADK HITL confirmation).
5. **Google ADK Multi-Agent Life Coach & 3-Layer FinOps Optimization:**
   - **`before_model_callback` Cost Router:** Routes ~85% of routine turns (quick task capture, habit check-ins, maintenance sweeps) to **`gemini-3.5-flash-lite` (`$0.30/1M` tokens — 88% savings vs. Pro)** and reserves **`gemini-3.8-flash` (`$0.75/1M` introductory input tokens)** for deep behavioral coaching and obstacle troubleshooting.
   - **ADK `ContextCacheConfig` & `EventsCompactionConfig`:** Discounts repeated system/coaching instructions by up to **90%** and compacts session events every `20` turns so multi-month life-coaching conversations stay fast and inexpensive.

---

## 🏗️ System & Multi-Agent Architecture

```mermaid
flowchart TB
    subgraph Clients["1. Cross-Device Clients (Desktop & Mobile PWA)"]
        DesktopUI["💻 Desktop Split-Workspace<br/>(Focus Stream • Habit Rings • Coach Panel)"]
        MobilePWA["📱 Installable Mobile PWA<br/>(Bottom Nav • Voice Capture • Service Worker)"]
        CollabLink["🤝 Collaborator Proposal View<br/>(Authenticated Peer or /share/:token Capability Link)"]
    end

    subgraph SecurityEdge["2. Hardened FastAPI BFF Security Edge (127.0.0.1:8085)"]
        AuthGate["🔐 OAuth / Firebase ID Token Verifier<br/>__Host-stride_session HttpOnly Cookie + Local Demo Switcher"]
        SecMiddleware["🛡️ BFF Security Middleware<br/>Double-Submit X-CSRF-Token • Rate Limiter • CSP • Method Allow-List (GET/POST)"]
        CronGate["⏰ OIDC Scheduler Triggers<br/>(/api/v1/cron/morning | midday | evening)"]
    end

    subgraph ADKCore["3. Google ADK Multi-Agent Life Coach & FinOps Core"]
        ModelRouter["🧭 FinOps before_model_callback + ContextCacheConfig<br/>85% gemini-3.5-flash-lite ($0.30/1M) | 15% gemini-3.8-flash ($0.75/1M)"]
        RootCoach["🧠 personal_life_coach_agent (LlmAgent)<br/>PreloadMemoryTool + EventsCompactionConfig(20) + ToolContext"]
        TriageAgent["⚡ task_errand_triage_specialist<br/>(AgentTool: NL Parsing, RRULE/Cadence)"]
        HabitAgent["🏋️ habit_discipline_specialist<br/>(AgentTool: Streaks, Never Miss Twice, 2-Min MVE)"]
        InboxTools["📥 Owner-Scoped FunctionTools + HITL Gate<br/>(Server-Injected owner_uid + require_confirmation)"]
    end

    subgraph StorageAndChannels["4. Zero-Idle-Cost Storage & 4 Proactive Channels"]
        RepoLayer["🗄️ Tenant-Isolated Repository (users/{owner_uid}/...)<br/>Firestore Native Mode (Prod Free Tier) ↔ Parameterized SQLite (Local Dev)"]
        GCalSync["📅 Google Calendar & Tasks Sync"]
        NotifyHub["🔔 Timezone & Quiet-Hours Notification Hub<br/>(Web Push VAPID • Email • Telegram/WhatsApp/SMS)"]
    end

    DesktopUI & MobilePWA --> AuthGate --> SecMiddleware --> RootCoach
    CollabLink --> SecMiddleware
    CronGate --> RootCoach
    RootCoach --> ModelRouter
    RootCoach --> TriageAgent & HabitAgent & InboxTools
    TriageAgent & HabitAgent & InboxTools --> RepoLayer
    InboxTools --> GCalSync
    CronGate --> NotifyHub
```

---

## 💰 GCP Always Free Tier & FinOps Breakdown (`~$0.08 – $0.40 / month`)

| GCP Layer | Service & Configuration | GCP Always Free Tier Allowance | Est. Monthly Cost (1–5 Users) |
| :--- | :--- | :--- | :---: |
| **Compute & PWA Hosting** | **Cloud Run** (`min-instances=0`, `max-instances=2`, `concurrency=36`, `512Mi`) | **2M requests/mo**, `180k` vCPU-s, `360k` GiB-s free | **`$0.00`** |
| **Database Persistence** | **Cloud Firestore (Native Mode)** + local **SQLite** parity | **1 GiB storage**, **50,000 reads/day**, **20,000 writes/day** free | **`$0.00`** |
| **Authentication** | **Identity Platform / Firebase Auth** (Google Sign-In OIDC) | **50,000 Monthly Active Users (MAUs)** free | **`$0.00`** |
| **Proactive Cron Check-Ins** | **Cloud Scheduler** (`morning`, `midday`, `evening`) | **3 free jobs/mo** per billing account | **`$0.00`** |
| **AI Coaching Inference** | **Gemini 3.5 Flash-Lite (`85%`) & 3.8 Flash (`15%`)** + `ContextCacheConfig` | `$0.30/1M` input (`flash-lite`) / `$0.75/1M` (`3.8-flash` intro) + 90% cache discount | **`~$0.15 – $0.80`** |
| **Total Monthly Run Rate** | **All Services Combined** | — | **`~$0.08 – $0.40 / mo`** |

---

## 🚀 Quickstart (3 Ways to Run)

### 1. Deterministic `<1s` End-to-End CLI Showcase (`demo.py --dry-run`)
Verifies all 6 architectural subsystems (Tenant Storage, Habit "Never Miss Twice" MVE Rescue, Maintenance Horizon Sweep, Collaborative Inbox Approval, Google Calendar Sync, and ADK FinOps Model Routing):

```bash
cd demos/personal-ai-coach-todo
uv run python demo.py --dry-run
```

### 2. Interactive Desktop & Mobile PWA Web UI (`web_ui.py` on `127.0.0.1:8085`)
Launches the hardened FastAPI BFF & responsive PWA on `http://127.0.0.1:8085` (auto-forwarded by VS Code Remote SSH on Cloudtop). Set `ENABLE_LIVE_LLM=true`, `GOOGLE_CLOUD_PROJECT=<your-project>`, and `SQLITE_DB_PATH=./data/stride_local.db` in `.env` to run live Vertex AI coaching (`gemini-3.5-flash-lite` / `gemini-3.8-flash`) with persistent local storage:

```bash
cd demos/personal-ai-coach-todo
uv run python web_ui.py
# Open http://localhost:8085 in your desktop or mobile browser
```

### 3. Automated Pytest Verification Suite (`14` Tests Across All Phases)
```bash
cd demos/personal-ai-coach-todo
uv run pytest -v
```

---

## ☁️ Deploying to GCP Always Free Tier

Use either the automated Cloud Run script ([`deploy/deploy_cloud_run_free_tier.sh`](./deploy/deploy_cloud_run_free_tier.sh)) or declarative Terraform ([`deploy/terraform/main.tf`](./deploy/terraform/main.tf)):

```bash
cd demos/personal-ai-coach-todo
export GOOGLE_CLOUD_PROJECT="your-gcp-project-id"
bash deploy/deploy_cloud_run_free_tier.sh
```
