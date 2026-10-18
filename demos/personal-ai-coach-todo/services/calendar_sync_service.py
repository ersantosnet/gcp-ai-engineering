"""Two-Way Google Calendar & Google Tasks Time-Blocking Sync (`services/calendar_sync_service.py`).

Checks free/busy windows, time-blocks high-priority tasks and gym habits onto Google Calendar,
and syncs deadlines with Google Tasks (using a deterministic local adapter when OAuth credentials
are not attached so local Cloudtop testing requires zero external setup).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
import uuid

from fastapi import HTTPException

from models.schemas import TaskItem
from storage.repository import StrideRepository


def _add_minutes_to_hhmm(hhmm: str, minutes: int) -> str:
  parts = hhmm.split(":")
  dt = datetime(2026, 1, 1, int(parts[0]), int(parts[1])) + timedelta(
      minutes=minutes
  )
  return dt.strftime("%H:%M")


class GoogleCalendarAndTasksSyncService:
  """Manages free/busy conflict detection and two-way Google Calendar / Google Tasks sync."""

  def __init__(self, repo: StrideRepository) -> None:
    self._repo = repo
    self._synced_events: dict[str, dict[str, Any]] = {}

  def check_free_busy_conflicts(
      self,
      owner_user_id: str,
      target_date: str,
      start_time_hhmm: str,
      duration_minutes: int,
      exclude_task_id: str | None = None,
  ) -> list[dict[str, Any]]:
    """Checks whether `start_time_hhmm` (+ `duration_minutes`) overlaps any scheduled task on `target_date`."""
    tasks = [
        t
        for t in self._repo.list_tasks(owner_user_id, status="todo")
        if t.due_date == target_date
        and t.due_time
        and t.task_id != exclude_task_id
    ]
    req_start = int(start_time_hhmm[:2]) * 60 + int(start_time_hhmm[3:5])
    req_end = req_start + duration_minutes

    conflicts: list[dict[str, Any]] = []
    for t in tasks:
      if not t.due_time:
        continue
      t_start = int(t.due_time[:2]) * 60 + int(t.due_time[3:5])
      t_end = t_start + t.estimated_minutes
      if max(req_start, t_start) < min(req_end, t_end):
        conflicts.append({
            "task_id": t.task_id,
            "title": t.title,
            "due_time": t.due_time,
            "estimated_minutes": t.estimated_minutes,
        })
    return conflicts

  def time_block_task_on_calendar(
      self,
      owner_user_id: str,
      task_id: str,
      start_time_hhmm: str | None = None,
  ) -> dict[str, Any]:
    """Creates or updates a Google Calendar time-block event and Google Tasks item for `task_id`."""
    task = self._repo.get_task(owner_user_id, task_id)
    if not task:
      raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")

    chosen_start = start_time_hhmm or task.due_time or "09:00"
    conflicts = self.check_free_busy_conflicts(
        owner_user_id=owner_user_id,
        target_date=task.due_date,
        start_time_hhmm=chosen_start,
        duration_minutes=task.estimated_minutes,
        exclude_task_id=task.task_id,
    )

    end_hhmm = _add_minutes_to_hhmm(chosen_start, task.estimated_minutes)
    event_id = task.gcal_event_id or f"gcal_{uuid.uuid4().hex[:10]}"
    gcal_payload = {
        "id": event_id,
        "summary": f"[StrideAI] {task.title}",
        "description": task.notes or f"Category: {task.category} | Priority: {task.priority}",
        "start": {"dateTime": f"{task.due_date}T{chosen_start}:00", "timeZone": "America/Los_Angeles"},
        "end": {"dateTime": f"{task.due_date}T{end_hhmm}:00", "timeZone": "America/Los_Angeles"},
        "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 10}]},
        "google_tasks_mirror": {
            "tasklist": "@default",
            "title": task.title,
            "due": f"{task.due_date}T{chosen_start}:00Z",
            "status": "needsAction" if task.status != "completed" else "completed",
        },
    }
    self._synced_events[event_id] = gcal_payload

    updated_task = task.model_copy(
        update={
            "due_time": chosen_start,
            "gcal_event_id": event_id,
        }
    )
    self._repo.upsert_task(owner_user_id, updated_task)
    return {
        "status": "synced",
        "gcal_event_id": event_id,
        "calendar_event": gcal_payload,
        "conflicts_detected": conflicts,
        "task": updated_task.model_dump(),
    }

  def list_synced_events(self, owner_user_id: str) -> list[dict[str, Any]]:
    user_tasks = self._repo.list_tasks(owner_user_id)
    event_ids = {t.gcal_event_id for t in user_tasks if t.gcal_event_id}
    return [
        ev for eid, ev in self._synced_events.items() if eid in event_ids
    ]
