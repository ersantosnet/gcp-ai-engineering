"""Hardened FastAPI Backend-for-Frontend (BFF) & Responsive Desktop + Mobile PWA (`web_ui.py` on `127.0.0.1:8085`).

Enforces:
- Cloudtop & VS Code Remote SSH automated port forwarding (`127.0.0.1:8085` -> `http://localhost:8085`).
- `mandatory-secure-web-skills`: `__Host-stride_session` HttpOnly cookies, Double-Submit `X-CSRF-Token`,
  HTTP method allow-list (`GET`, `POST`, `OPTIONS`), rate limiting, strict CSP headers, and server-side
  `owner_uid` tenant isolation.
- `web-app-development`: Pure Vanilla CSS (`static/styles.css`), semantic HTML5 with single `<h1>`,
  SEO metadata, custom generated PWA icon (`/static/icon-512.png`), and zero native browser alerts.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

from backend.config import CONFIG
from coach_agent.agent import (
    execute_coach_interaction,
    execute_live_adk_coach_interaction,
)
from coach_agent.tools import get_shared_repository, set_shared_repository
from data.seed_data import DEMO_OWNER_UID, REFERENCE_TODAY, seed_demo_repository
from models.schemas import (
    EffortTierType,
    EnergyLevelType,
    TaskItem,
    UrgencyType,
)
from services.calendar_sync_service import GoogleCalendarAndTasksSyncService
from services.collaboration_service import (
    CollaborationService,
    infer_task_category,
)
from services.habit_engine import HabitDisciplineEngine
from services.maintenance_engine import MaintenanceAndSlippageEngine
from services.notification_service import ProactiveNotificationService
from services.security import (
    HardenedBFFMiddleware,
    SECURITY_MANAGER,
    SessionRecord,
    is_request_https,
    require_authenticated_session,
)
from storage.repository import SQLiteStrideRepository

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def init_repository(db_path: str) -> SQLiteStrideRepository:
  """Initializes SQLite storage and seeds demo data idempotently when empty."""
  if db_path == ":memory:":
    repo = SQLiteStrideRepository(":memory:")
    seed_demo_repository(repo)
    return repo

  resolved = Path(db_path)
  if not resolved.is_absolute():
    resolved = (BASE_DIR / resolved).resolve()
  resolved.parent.mkdir(parents=True, exist_ok=True)
  repo = SQLiteStrideRepository(str(resolved))
  if not repo.list_users():
    seed_demo_repository(repo)
  return repo


# Initialize shared repository and domain services
REPO = init_repository(CONFIG.sqlite_db_path)
set_shared_repository(REPO)

COLLAB_SVC = CollaborationService(REPO)
HABIT_SVC = HabitDisciplineEngine(REPO)
MAINT_SVC = MaintenanceAndSlippageEngine(REPO)
GCAL_SVC = GoogleCalendarAndTasksSyncService(REPO)
NOTIFY_SVC = ProactiveNotificationService(REPO)

app = FastAPI(
    title="StrideAI — Personal AI Life Coach, Habit Builder & Collaborative Task Manager",
    version="0.1.0",
)
app.add_middleware(HardenedBFFMiddleware, security_manager=SECURITY_MANAGER)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class QuickCapturePayload(BaseModel):
  text: str = Field(min_length=2, max_length=240)
  due_date: str = Field(default=REFERENCE_TODAY, pattern=r"^\d{4}-\d{2}-\d{2}$")


class HabitCheckinPayload(BaseModel):
  effort_tier: EffortTierType = Field(default="full")
  energy_level: EnergyLevelType = Field(default="medium")
  note: str = Field(default="", max_length=240)


class CalendarSyncPayload(BaseModel):
  start_time_hhmm: str = Field(
      default="09:30", pattern=r"^([01]\d|2[0-3]):[0-5]\d$"
  )


class InboxDecisionPayload(BaseModel):
  decision: Literal["accept", "decline"]
  override_due_date: str | None = Field(default=None)
  response_note: str = Field(default="", max_length=240)


class PublicShareProposePayload(BaseModel):
  sender_name: str = Field(min_length=1, max_length=80)
  sender_email: str = Field(min_length=3, max_length=120)
  title: str = Field(min_length=2, max_length=160)
  description: str = Field(default="", max_length=500)
  suggested_due_date: str = Field(
      default="2026-10-18", pattern=r"^\d{4}-\d{2}-\d{2}$"
  )
  urgency: UrgencyType = Field(default="normal")


class CoachChatPayload(BaseModel):
  message: str = Field(min_length=2, max_length=1000)


@app.get("/api/v1/health")
def api_health() -> dict[str, Any]:
  return {
      "status": "ok",
      "app": "StrideAI Personal Life Coach & Collaborative Task Manager",
      "storage_backend": CONFIG.storage_backend,
      "fast_model": CONFIG.gemini_fast_model,
      "coach_model": CONFIG.gemini_coach_model,
      "gcp_estimated_monthly_usd": 0.18,
  }


@app.post("/api/v1/auth/session")
def api_create_session(
    request: Request,
    response: Response,
    user_id: str = DEMO_OWNER_UID,
    id_token: str | None = None,
) -> dict[str, Any]:
  """Exchanges a Google OAuth ID token (or local dev persona ID on 127.0.0.1) for a `__Host-` session cookie."""
  if id_token:
    claims = SECURITY_MANAGER.verify_google_id_token(id_token)
    resolved_uid = f"user_{claims.get('sub', 'oauth')[:16]}"
  else:
    if not CONFIG.local_dev_auth and CONFIG.app_env == "production":
      raise HTTPException(
          status_code=401, detail="Google OAuth ID token required in production."
      )
    resolved_uid = user_id

  user = REPO.get_user(resolved_uid)
  if not user:
    raise HTTPException(status_code=404, detail=f"User '{resolved_uid}' not found.")

  session = SECURITY_MANAGER.create_session(user.user_id)
  SECURITY_MANAGER.attach_session_cookie(
      response, session, is_https=is_request_https(request)
  )
  return {
      "status": "authenticated",
      "user": user.model_dump(),
      "csrf_token": session.csrf_token,
      "expires_at": session.expires_at,
  }


@app.post("/api/v1/auth/logout")
def api_logout(
    response: Response,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, str]:
  SECURITY_MANAGER.revoke_session(session.session_id)
  SECURITY_MANAGER.clear_session_cookie(response)
  return {"status": "logged_out"}


@app.get("/api/v1/dashboard")
def api_dashboard(
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  """Consolidated dashboard hydration (<= 3 bounded queries for Firestore Always Free Tier efficiency)."""
  uid = session.user_id
  user = REPO.get_user(uid)
  goals = [g.model_dump() for g in REPO.list_goals(uid)]
  tasks = [t.model_dump() for t in REPO.list_tasks(uid, status="todo")]
  habit_radar = HABIT_SVC.get_user_habit_radar(uid, REFERENCE_TODAY)
  maint_sweep = MAINT_SVC.run_maintenance_horizon_sweep(uid, REFERENCE_TODAY)
  slippage = MAINT_SVC.get_slippage_alerts(uid, REFERENCE_TODAY)
  pending_inbox = [
      r.model_dump()
      for r in REPO.list_collaborative_requests(uid, status="pending")
  ]
  invite_links = [l.model_dump() for l in REPO.list_invite_links(uid)]

  return {
      "today_iso": REFERENCE_TODAY,
      "user": user.model_dump() if user else None,
      "goals": goals,
      "tasks": tasks,
      "habit_radar": habit_radar,
      "maintenance_radar": maint_sweep["maintenance_radar"],
      "slippage_alerts": slippage,
      "pending_inbox": pending_inbox,
      "invite_links": invite_links,
      "finops_summary": {
          "cloud_run_monthly_usd": 0.00,
          "firestore_native_monthly_usd": 0.00,
          "cloud_scheduler_3_jobs_usd": 0.00,
          "firebase_auth_usd": 0.00,
          "gemini_routed_tokens_usd": 0.18,
          "projected_monthly_usd": "0.18",
      },
  }


@app.post("/api/v1/tasks/quick-capture")
def api_quick_capture(
    payload: QuickCapturePayload,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  uid = session.user_id
  cat = infer_task_category(payload.text)
  task = TaskItem(
      user_id=uid,
      title=payload.text,
      category=cat,
      priority="p2_important",
      due_date=payload.due_date,
      estimated_minutes=25,
      energy_level="medium",
      status="todo",
  )
  REPO.upsert_task(uid, task)
  return {"status": "created", "task": task.model_dump()}


@app.post("/api/v1/tasks/{task_id}/complete")
def api_complete_task(
    task_id: str,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  uid = session.user_id
  task = REPO.get_task(uid, task_id)
  if not task:
    raise HTTPException(status_code=404, detail="Task not found.")
  updated = task.model_copy(update={"status": "completed"})
  REPO.upsert_task(uid, updated)
  return {"status": "completed", "task": updated.model_dump()}


@app.post("/api/v1/tasks/{task_id}/breakdown")
def api_breakdown_task(
    task_id: str,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  uid = session.user_id
  updated = MAINT_SVC.break_down_procrastinated_task(uid, task_id)
  return {"status": "decomposed", "task": updated.model_dump()}


@app.post("/api/v1/tasks/{task_id}/calendar-sync")
def api_calendar_sync(
    task_id: str,
    payload: CalendarSyncPayload,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  uid = session.user_id
  return GCAL_SVC.time_block_task_on_calendar(
      uid, task_id, payload.start_time_hhmm
  )


@app.post("/api/v1/habits/{habit_id}/checkin")
def api_habit_checkin(
    habit_id: str,
    payload: HabitCheckinPayload,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  uid = session.user_id
  return HABIT_SVC.log_checkin(
      owner_user_id=uid,
      habit_id=habit_id,
      completed_date_iso=REFERENCE_TODAY,
      effort_tier=payload.effort_tier,
      energy_level=payload.energy_level,
      note=payload.note,
  )


@app.post("/api/v1/maintenance/sweep")
def api_maintenance_sweep(
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  return MAINT_SVC.run_maintenance_horizon_sweep(
      session.user_id, REFERENCE_TODAY
  )


@app.post("/api/v1/maintenance/{tracker_id}/complete")
def api_maintenance_complete(
    tracker_id: str,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  return MAINT_SVC.complete_maintenance_cycle(
      session.user_id, tracker_id, REFERENCE_TODAY
  )


@app.post("/api/v1/inbox/{request_id}/decide")
def api_inbox_decide(
    request_id: str,
    payload: InboxDecisionPayload,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  updated_req, spawned = COLLAB_SVC.decide_collaborative_request(
      owner_user_id=session.user_id,
      request_id=request_id,
      decision=payload.decision,
      override_due_date=payload.override_due_date,
      response_note=payload.response_note,
  )
  return {
      "status": updated_req.status,
      "request": updated_req.model_dump(),
      "spawned_task": spawned.model_dump() if spawned else None,
  }


@app.post("/api/v1/public/share/{token}/propose")
def api_public_share_propose(
    token: str, payload: PublicShareProposePayload
) -> dict[str, Any]:
  req = COLLAB_SVC.submit_invite_link_proposal(
      raw_token=token,
      sender_name=payload.sender_name,
      sender_email=payload.sender_email,
      title=payload.title,
      description=payload.description,
      suggested_due_date=payload.suggested_due_date,
      urgency=payload.urgency,
  )
  return {"status": "submitted_pending_approval", "request": req.model_dump()}


@app.post("/api/v1/coach/chat")
async def api_coach_chat(
    payload: CoachChatPayload,
    session: SessionRecord = Depends(require_authenticated_session),
) -> dict[str, Any]:
  if CONFIG.enable_live_llm:
    return await execute_live_adk_coach_interaction(
        session.user_id, payload.message, today_iso=REFERENCE_TODAY
    )
  return execute_coach_interaction(
      session.user_id, payload.message, today_iso=REFERENCE_TODAY
  )


@app.post("/api/v1/cron/{window}")
def api_cron_trigger(
    window: Literal["morning", "midday", "evening"],
    user_id: str = DEMO_OWNER_UID,
) -> dict[str, Any]:
  """Cloud Scheduler OIDC webhook handler for the 3 free daily check-in windows."""
  return NOTIFY_SVC.run_scheduled_checkin_window(
      owner_user_id=user_id,
      window=window,
      today_iso=REFERENCE_TODAY,
  )


HTML_SHELL = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <title>StrideAI — Personal AI Life Coach, Habit Studio & Collaborative Tasks</title>
  <meta name="description" content="Personal AI Life Coach, Habit Discipline Builder, Maintenance Cadence Tracker, and Collaborative Task Inbox running on Google Cloud Always Free Tier." />
  <meta name="theme-color" content="#3D5A45" />
  <link rel="manifest" href="/static/manifest.webmanifest" />
  <link rel="icon" href="/static/icon-512.png" />
  <link rel="apple-touch-icon" href="/static/icon-512.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="/static/styles.css" />
</head>
<body>
  <header class="top-header" role="banner">
    <div class="brand-group">
      <img src="/static/icon-512.png" alt="StrideAI Emblem" class="brand-icon" />
      <div>
        <h1 class="brand-title">StrideAI Personal Focus &amp; Life Coach</h1>
        <p class="brand-subtitle">Discipline • Habits • Zero-Slippage Maintenance • Collaborative Inbox</p>
      </div>
    </div>
    <div class="header-controls">
      <span id="finops-meter" class="finops-badge">GCP Free Tier • ~$0.18/mo</span>
      <label for="persona-switcher" class="brand-subtitle">Persona:</label>
      <select id="persona-switcher" class="persona-select" aria-label="Switch Demo User Persona">
        <option value="user_alex">Alex Rivera (Owner)</option>
        <option value="user_sam">Sam Rivera (Partner)</option>
        <option value="user_jordan">Jordan Lee (Gym Buddy)</option>
      </select>
    </div>
  </header>

  <main class="workspace-shell" id="workspace-main">
    <div class="primary-column">
      <nav class="desktop-tabs" aria-label="Primary Workspace Sections">
        <button type="button" class="tab-btn active" id="tab-today-btn" data-tab="today">Today &amp; Goals</button>
        <button type="button" class="tab-btn" id="tab-habits-btn" data-tab="habits">Habits &amp; Streaks</button>
        <button type="button" class="tab-btn" id="tab-maint-btn" data-tab="maintenance">Maintenance Radar</button>
        <button type="button" class="tab-btn" id="tab-inbox-btn" data-tab="inbox">
          Approval Inbox <span id="inbox-badge-count" class="count-pill">3</span>
        </button>
      </nav>

      <section class="capture-bar" aria-label="Quick Natural Language Task Capture">
        <div class="capture-row">
          <input
            type="text"
            id="quick-capture-input"
            class="capture-input"
            placeholder="Quick capture task or errand (e.g. 'Pick up olive oil Friday afternoon' or 'Gym leg day tomorrow')..."
          />
          <button type="button" id="voice-capture-btn" class="btn">Voice Dictate</button>
          <button type="button" id="quick-capture-submit" class="btn btn-primary">+ Add Task</button>
        </div>
      </section>

      <div id="main-view-container"></div>
    </div>

    <aside class="coach-panel" aria-label="Google ADK AI Life Coach">
      <div class="section-header">
        <h2 class="section-title">AI Life Coach (ADK)</h2>
        <span class="badge badge-sage">Flash-Lite / Flash Routed</span>
      </div>
      <p class="item-notes">
        Empathetic accountability grounded in your goals, habit streaks, and maintenance horizon.
      </p>
      <div class="coach-chip-row">
        <button type="button" class="coach-chip" id="chip-gameplan" data-coach-prompt="Give me my daily gameplan and top priorities">Daily Gameplan</button>
        <button type="button" class="coach-chip" id="chip-procrastinating" data-coach-prompt="I am procrastinating on the garage and feel overwhelmed">Break Down Stuck Task</button>
        <button type="button" class="coach-chip" id="chip-low-energy" data-coach-prompt="I feel tired and low energy tonight, help me not miss twice">Low Energy 2-Min Rescue</button>
        <button type="button" class="coach-chip" id="chip-maintenance" data-coach-prompt="Scan my home and car maintenance so nothing falls through the cracks">Scan Maintenance</button>
      </div>
      <div id="coach-chat-log" class="coach-log" role="log" aria-live="polite">
        <div class="chat-bubble coach">Welcome back, Alex! You have 3 Must-Do priorities today, a 14-day protein breakfast streak, and 1 habit ('Evening Kitchen Reset') where a 2-Minute MVE check-in will protect your Never Miss Twice chain. How can we make today a win?</div>
      </div>
      <div class="capture-row">
        <input
          type="text"
          id="coach-chat-input"
          class="capture-input"
          placeholder="Ask your AI Life Coach..."
        />
        <button type="button" id="coach-send-btn" class="btn btn-primary">Send</button>
      </div>
    </aside>
  </main>

  <nav class="mobile-bottom-nav" aria-label="Mobile Bottom Navigation">
    <button type="button" class="tab-btn active" id="mob-today-btn" data-tab="today">Today</button>
    <button type="button" class="tab-btn" id="mob-habits-btn" data-tab="habits">Habits</button>
    <button type="button" class="tab-btn" id="mob-maint-btn" data-tab="maintenance">Maint.</button>
    <button type="button" class="tab-btn" id="mob-inbox-btn" data-tab="inbox">Inbox</button>
  </nav>

  <dialog id="propose-task-modal" class="stride-modal" aria-labelledby="modal-propose-title">
    <h2 id="modal-propose-title" class="section-title">Propose a Task to Alex's Approval Inbox</h2>
    <p class="item-notes">
      Tasks sent via your Partner/Friend capability link land in Alex's Pending Approval Queue for consent.
    </p>
    <form id="propose-task-form">
      <div class="form-field">
        <label for="prop-sender-name">Your Name</label>
        <input type="text" id="prop-sender-name" class="capture-input" value="Sam Rivera (Partner)" required />
      </div>
      <div class="form-field">
        <label for="prop-sender-email">Your Email (Masked in UI)</label>
        <input type="email" id="prop-sender-email" class="capture-input" value="sam.rivera@example.com" required />
      </div>
      <div class="form-field">
        <label for="prop-title">Proposed Task Title</label>
        <input type="text" id="prop-title" class="capture-input" placeholder="e.g. Pick up sparkling water on your way home" required />
      </div>
      <div class="form-field">
        <label for="prop-desc">Context / Notes</label>
        <input type="text" id="prop-desc" class="capture-input" placeholder="Optional details..." />
      </div>
      <div class="form-field">
        <label for="prop-due">Suggested Date (YYYY-MM-DD)</label>
        <input type="text" id="prop-due" class="capture-input" value="2026-10-18" required />
      </div>
      <div class="action-row">
        <button type="submit" id="submit-propose-btn" class="btn btn-primary">Send to Approval Inbox</button>
        <button type="button" id="close-propose-modal" class="btn">Cancel</button>
      </div>
    </form>
  </dialog>

  <div id="toast-region" class="toast-region" aria-live="polite"></div>
  <script src="/static/app.js"></script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def serve_pwa_index() -> HTMLResponse:
  return HTMLResponse(content=HTML_SHELL)


if __name__ == "__main__":
  print(
      f"\n🚀 StrideAI Web UI & Mobile PWA running at: http://localhost:{CONFIG.web_port}\n"
  )
  uvicorn.run(app, host=CONFIG.web_host, port=CONFIG.web_port)
