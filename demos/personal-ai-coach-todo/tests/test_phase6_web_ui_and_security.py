"""Phase 6 Test Suite: FastAPI BFF Endpoints, PWA Assets, CLI Demo & Mandatory Security Static Scan."""

from __future__ import annotations

from pathlib import Path
import re

from fastapi.testclient import TestClient

from data.seed_data import DEMO_OWNER_UID, DEMO_RAW_INVITE_TOKEN
from demo import run_dry_run_showcase
from services.security import CSRF_HEADER_NAME
from web_ui import BASE_DIR, app


def test_pwa_shell_manifest_service_worker_and_end_to_end_bff_flow() -> None:
  client = TestClient(app)

  # 1. Verify PWA HTML shell, Web Manifest, Service Worker, and custom generated icon
  root_res = client.get("/")
  assert root_res.status_code == 200
  assert "<h1 class=\"brand-title\">" in root_res.text
  assert "Content-Security-Policy" in root_res.headers

  manifest_res = client.get("/static/manifest.webmanifest")
  assert manifest_res.status_code == 200
  assert manifest_res.json()["short_name"] == "StrideAI"

  sw_res = client.get("/static/sw.js")
  assert sw_res.status_code == 200
  assert "push" in sw_res.text

  icon_res = client.get("/static/icon-512.png")
  assert icon_res.status_code == 200
  assert len(icon_res.content) > 1000

  # 2. Authenticate session and fetch consolidated dashboard
  auth_res = client.post(
      "/api/v1/auth/session", params={"user_id": DEMO_OWNER_UID}
  )
  assert auth_res.status_code == 200
  csrf = auth_res.json()["csrf_token"]
  headers = {CSRF_HEADER_NAME: csrf}

  dash_res = client.get("/api/v1/dashboard")
  assert dash_res.status_code == 200
  dash = dash_res.json()
  assert dash["user"]["email_masked"] == "a***@example.com"
  assert len(dash["goals"]) >= 4
  assert len(dash["habits"] if "habits" in dash else dash["habit_radar"]["habits"]) >= 5

  # 3. Quick capture task, breakdown task, calendar sync, habit check-in, maintenance sweep, coach chat
  cap_res = client.post(
      "/api/v1/tasks/quick-capture",
      json={"text": "Buy new running socks on Friday", "due_date": "2026-10-18"},
      headers=headers,
  )
  assert cap_res.status_code == 200
  new_task_id = cap_res.json()["task"]["task_id"]

  cal_res = client.post(
      f"/api/v1/tasks/{new_task_id}/calendar-sync",
      json={"start_time_hhmm": "10:00"},
      headers=headers,
  )
  assert cal_res.status_code == 200
  assert cal_res.json()["status"] == "synced"

  coach_res = client.post(
      "/api/v1/coach/chat",
      json={"message": "Help me stop procrastinating on my garage task"},
      headers=headers,
  )
  assert coach_res.status_code == 200
  assert coach_res.json()["routing"]["selected_model"] == "gemini-3.8-flash"

  # 4. Public capability share link submission & cron check-in
  share_res = client.post(
      f"/api/v1/public/share/{DEMO_RAW_INVITE_TOKEN}/propose",
      json={
          "sender_name": "Sam Rivera",
          "sender_email": "sam@example.com",
          "title": "Pick up almond milk",
          "description": "Unsweetened vanilla",
          "suggested_due_date": "2026-10-18",
          "urgency": "normal",
      },
  )
  assert share_res.status_code == 200

  cron_res = client.post("/api/v1/cron/morning")
  assert cron_res.status_code == 200
  assert cron_res.json()["delivery"]["status"] == "dispatched"


def test_cli_dry_run_showcase() -> None:
  summary = run_dry_run_showcase()
  assert summary["fast_model"] == "gemini-3.5-flash-lite"
  assert summary["coach_model"] == "gemini-3.8-flash"
  assert summary["collaborative_status"] == "accepted"


def test_static_security_and_ui_compliance_scan() -> None:
  """Verifies zero unsafe DOM APIs, zero localStorage tokens, and zero native browser blocking dialogs."""
  forbidden_frontend_patterns = [
      r"\.innerHTML\b",
      r"\.outerHTML\b",
      r"document\.write\s*\(",
      r"insertAdjacentHTML\s*\(",
      r"dangerouslySetInnerHTML",
      r"localStorage\.",
      r"sessionStorage\.",
      r"\bwindow\.alert\s*\(",
      r"(?<![a-zA-Z0-9_])alert\s*\(",
      r"\bwindow\.confirm\s*\(",
      r"(?<![a-zA-Z0-9_])confirm\s*\(",
      r"\bwindow\.prompt\s*\(",
      r"(?<![a-zA-Z0-9_])prompt\s*\(",
  ]
  files_to_scan = [
      BASE_DIR / "static" / "app.js",
      BASE_DIR / "static" / "sw.js",
      BASE_DIR / "static" / "styles.css",
      BASE_DIR / "web_ui.py",
  ]
  for file_path in files_to_scan:
    content = Path(file_path).read_text(encoding="utf-8")
    for pat in forbidden_frontend_patterns:
      matches = re.findall(pat, content)
      assert not matches, (
          f"Forbidden pattern '{pat}' found in {file_path.name}: {matches}"
      )


def test_persistent_sqlite_init_is_idempotent(tmp_path: Path) -> None:
  """Verifies file-backed SQLite seeds once and preserves user mutations across restarts."""
  from models.schemas import TaskItem
  from web_ui import init_repository

  db_file = tmp_path / "stride_test.db"
  repo1 = init_repository(str(db_file))
  initial_count = len(repo1.list_tasks(DEMO_OWNER_UID))
  assert initial_count > 0

  repo1.upsert_task(
      DEMO_OWNER_UID,
      TaskItem(
          task_id="task_custom_persisted",
          user_id=DEMO_OWNER_UID,
          title="Verify persistent SQLite restart",
          category="deep_work",
          priority="p2_important",
          due_date="2026-10-18",
      ),
  )

  # Re-opening the same DB must NOT overwrite or duplicate seeded records
  repo2 = init_repository(str(db_file))
  tasks_after_restart = repo2.list_tasks(DEMO_OWNER_UID)
  assert len(tasks_after_restart) == initial_count + 1
  assert any(t.task_id == "task_custom_persisted" for t in tasks_after_restart)
