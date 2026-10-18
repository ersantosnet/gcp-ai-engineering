"""Phase 5 Test Suite: Google Calendar 2-Way Sync, Quiet-Hours Notification Hub & 3 Cloud Scheduler Windows."""

from __future__ import annotations

from data.seed_data import DEMO_OWNER_UID, REFERENCE_TODAY, seed_demo_repository
from services.calendar_sync_service import GoogleCalendarAndTasksSyncService
from services.notification_service import (
    ProactiveNotificationService,
    is_within_quiet_hours,
)
from storage.repository import SQLiteStrideRepository


def test_google_calendar_and_tasks_time_blocking_and_conflict_check() -> None:
  repo = SQLiteStrideRepository(":memory:")
  seed_demo_repository(repo)
  cal = GoogleCalendarAndTasksSyncService(repo)

  # 1. Time-block 'task_top1_gym_upper' at 07:30 (no conflicts)
  sync_res = cal.time_block_task_on_calendar(
      owner_user_id=DEMO_OWNER_UID,
      task_id="task_top1_gym_upper",
      start_time_hhmm="07:30",
  )
  assert sync_res["status"] == "synced"
  assert sync_res["gcal_event_id"].startswith("gcal_")
  assert len(sync_res["conflicts_detected"]) == 0

  # 2. Time-blocking another task at 07:45 on the same day detects the overlap with 07:30-08:15 gym
  overlap_res = cal.time_block_task_on_calendar(
      owner_user_id=DEMO_OWNER_UID,
      task_id="task_top2_errand_post_office",
      start_time_hhmm="07:45",
  )
  assert len(overlap_res["conflicts_detected"]) == 1
  assert (
      overlap_res["conflicts_detected"][0]["task_id"] == "task_top1_gym_upper"
  )


def test_quiet_hours_and_three_cloud_scheduler_windows() -> None:
  repo = SQLiteStrideRepository(":memory:")
  seed_demo_repository(repo)
  notifier = ProactiveNotificationService(repo)

  # 1. Verify quiet-hours wrap-around math (22:00 -> 07:00)
  assert is_within_quiet_hours("23:15", "22:00", "07:00") is True
  assert is_within_quiet_hours("05:45", "22:00", "07:00") is True
  assert is_within_quiet_hours("07:30", "22:00", "07:00") is False

  # 2. Execute all 3 free Cloud Scheduler windows (morning, midday, evening)
  morning = notifier.run_scheduled_checkin_window(
      DEMO_OWNER_UID, "morning", REFERENCE_TODAY, current_local_hhmm="07:30"
  )
  assert morning["delivery"]["status"] == "dispatched"
  assert "web_push_vapid" in morning["delivery"]["channels_delivered"]
  assert "email_digest" in morning["delivery"]["channels_delivered"]
  assert "telegram_webhook" in morning["delivery"]["channels_delivered"]

  midday = notifier.run_scheduled_checkin_window(
      DEMO_OWNER_UID, "midday", REFERENCE_TODAY, current_local_hhmm="12:30"
  )
  assert midday["delivery"]["status"] == "dispatched"

  evening = notifier.run_scheduled_checkin_window(
      DEMO_OWNER_UID, "evening", REFERENCE_TODAY, current_local_hhmm="20:00"
  )
  assert evening["delivery"]["status"] == "dispatched"
  assert "Never Miss Twice Rescue" in evening["delivery"]["title"]

  # 3. Verify quiet-hours suppression at 23:30
  late_night = notifier.run_scheduled_checkin_window(
      DEMO_OWNER_UID, "evening", REFERENCE_TODAY, current_local_hhmm="23:30"
  )
  assert late_night["delivery"]["status"] == "suppressed_quiet_hours"
