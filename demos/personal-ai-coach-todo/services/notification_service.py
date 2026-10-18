"""Multi-Channel Proactive Notification Hub & 3 Free-Tier Cloud Scheduler Windows (`services/notification_service.py`).

Supports the 4 user-selected proactive channels:
1. Web Push Notifications (RFC 8030 / VAPID payload structure for PWA Service Worker)
2. Email Digest / Alerts
3. Telegram / WhatsApp / SMS Webhook Payloads
4. In-App Proactive Check-In Stream

Enforces Quiet Hours (`quiet_hours_start` .. `quiet_hours_end`, default `22:00`..`07:00`) and executes
the 3 GCP Always Free Cloud Scheduler cron windows (`morning`, `midday`, `evening`).
"""

from __future__ import annotations

from typing import Any, Literal

from models.schemas import UserProfile, utc_now_iso
from services.habit_engine import HabitDisciplineEngine
from services.maintenance_engine import MaintenanceAndSlippageEngine
from storage.repository import StrideRepository

CronWindowType = Literal["morning", "midday", "evening"]


def is_within_quiet_hours(
    current_hhmm: str, quiet_start: str = "22:00", quiet_end: str = "07:00"
) -> bool:
  """Returns True if `current_hhmm` ('HH:MM') falls inside the user's quiet-hours window."""
  cur = int(current_hhmm[:2]) * 60 + int(current_hhmm[3:5])
  start = int(quiet_start[:2]) * 60 + int(quiet_start[3:5])
  end = int(quiet_end[:2]) * 60 + int(quiet_end[3:5])
  if start <= end:
    return start <= cur < end
  # Wraps across midnight (e.g. 22:00 -> 07:00)
  return cur >= start or cur < end


class ProactiveNotificationService:
  """Dispatches timezone & quiet-hours aware nudges across Web Push, Email, and Telegram/WhatsApp/SMS."""

  def __init__(self, repo: StrideRepository) -> None:
    self._repo = repo
    self._delivery_log: list[dict[str, Any]] = []

  def dispatch_nudge(
      self,
      user: UserProfile,
      window: str,
      title: str,
      body: str,
      current_local_hhmm: str = "08:00",
      action_url: str = "/",
  ) -> dict[str, Any]:
    """Dispatches a proactive check-in across the user's enabled notification channels unless in quiet hours."""
    if is_within_quiet_hours(
        current_local_hhmm, user.quiet_hours_start, user.quiet_hours_end
    ):
      suppressed = {
          "status": "suppressed_quiet_hours",
          "user_id": user.user_id,
          "window": window,
          "current_local_hhmm": current_local_hhmm,
          "quiet_hours": f"{user.quiet_hours_start}-{user.quiet_hours_end}",
          "title": title,
      }
      self._delivery_log.append(suppressed)
      return suppressed

    channel_payloads: list[dict[str, Any]] = []
    for ch in user.notification_channels:
      if ch == "web_push":
        channel_payloads.append({
            "channel": "web_push_vapid",
            "rfc8030_payload": {
                "title": title,
                "body": body,
                "icon": "/static/icon-512.png",
                "badge": "/static/icon-512.png",
                "data": {"url": action_url, "window": window},
            },
        })
      elif ch == "email":
        channel_payloads.append({
            "channel": "email_digest",
            "recipient_masked": user.email_masked,
            "subject": f"[StrideAI {window.title()}] {title}",
            "body_text": body,
        })
      elif ch in ("telegram", "whatsapp", "sms"):
        channel_payloads.append({
            "channel": f"{ch}_webhook",
            "message_markdown": f"*{title}*\n{body}",
            "quick_reply_buttons": [
                "Log 2-Min MVE",
                "View Top 3 Must-Dos",
                "Open Inbox",
            ],
        })

    record = {
        "status": "dispatched",
        "user_id": user.user_id,
        "window": window,
        "current_local_hhmm": current_local_hhmm,
        "title": title,
        "body": body,
        "channels_delivered": [c["channel"] for c in channel_payloads],
        "channel_payloads": channel_payloads,
        "dispatched_at": utc_now_iso(),
    }
    self._delivery_log.append(record)
    return record

  def run_scheduled_checkin_window(
      self,
      owner_user_id: str,
      window: CronWindowType,
      today_iso: str,
      current_local_hhmm: str | None = None,
  ) -> dict[str, Any]:
    """Executes one of the 3 free Cloud Scheduler check-in windows ('morning', 'midday', 'evening')."""
    user = self._repo.get_user(owner_user_id)
    if not user:
      raise ValueError(f"User '{owner_user_id}' not found.")

    habit_engine = HabitDisciplineEngine(self._repo)
    maint_engine = MaintenanceAndSlippageEngine(self._repo)

    default_times = {"morning": "07:30", "midday": "12:30", "evening": "20:00"}
    local_time = current_local_hhmm or default_times[window]

    if window == "morning":
      sweep = maint_engine.run_maintenance_horizon_sweep(
          owner_user_id, today_iso
      )
      must_dos = [
          t
          for t in self._repo.list_tasks(owner_user_id, status="todo")
          if t.priority == "p1_must_do" and t.due_date == today_iso
      ]
      inbox = self._repo.list_collaborative_requests(
          owner_user_id, status="pending"
      )
      title = f"Morning Gameplan: {len(must_dos)} Top Must-Dos & {sweep['newly_spawned_count']} Maintenance Alert(s)"
      body = (
          f"Good morning, {user.display_name}! Today's Must-Dos: "
          f"{', '.join(t.title for t in must_dos[:3]) or 'None'}. "
          f"Pending partner/friend task requests: {len(inbox)}."
      )
    elif window == "midday":
      errands = [
          t
          for t in self._repo.list_tasks(owner_user_id, status="todo")
          if t.category in ("errands", "nutrition") and t.due_date == today_iso
      ]
      title = f"Midday Momentum & Errand Batch ({len(errands)} remaining)"
      body = (
          f"Lunchtime check-in: You have {len(errands)} errand/nutrition item(s) today "
          f"({', '.join(t.title for t in errands[:2]) or 'All done!'}). Batch them on one trip!"
      )
    else:
      radar = habit_engine.get_user_habit_radar(owner_user_id, today_iso)
      at_risk = radar["never_miss_twice_alerts"]
      if at_risk:
        h = at_risk[0]
        title = f"Never Miss Twice Rescue: {h['title']}"
        body = (
            f"Protect your {h['current_streak']}-day streak before bed! "
            f"Do your 2-Minute Minimum Viable version now: '{h['minimum_viable_effort']}'."
        )
      else:
        title = f"Evening Reflection: {radar['completed_today_count']}/{radar['total_habits']} Habits Complete"
        body = "Awesome consistency today! Take 2 minutes to review tomorrow's Top 3 Must-Dos."

    delivery = self.dispatch_nudge(
        user=user,
        window=window,
        title=title,
        body=body,
        current_local_hhmm=local_time,
    )
    return {
        "window": window,
        "today_iso": today_iso,
        "delivery": delivery,
    }

  def list_delivery_log(self, owner_user_id: str | None = None) -> list[dict[str, Any]]:
    if owner_user_id:
      return [d for d in self._delivery_log if d.get("user_id") == owner_user_id]
    return list(self._delivery_log)
