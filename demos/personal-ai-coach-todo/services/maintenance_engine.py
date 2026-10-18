"""Recurring Maintenance Cadence Tracker & Anti-Slippage Radar (`services/maintenance_engine.py`).

Prevents important household, vehicle, health, and financial responsibilities from falling through the cracks:
1. Scans `maintenance_trackers` within `lead_time_days` of `next_due_date` (or overdue) and idempotently
   spawns an actionable `TaskItem` with step-by-step instructions.
2. When a maintenance task is completed, resets `next_due_date = completed_date + interval_days` (rolling cadence).
3. Scans active tasks for procrastination (`snooze_count >= 3`) or overdue dates (`due_date < today_iso`)
   and breaks stuck tasks into three 10-minute micro-steps.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException

from models.schemas import MaintenanceTracker, TaskItem
from storage.repository import StrideRepository


def _parse_iso_date(d_str: str) -> date:
  y, m, d = (int(part) for part in d_str.split("-"))
  return date(y, m, d)


class MaintenanceAndSlippageEngine:
  """Manages recurring maintenance horizon scanning, rolling resets, and anti-slippage task splitting."""

  def __init__(self, repo: StrideRepository) -> None:
    self._repo = repo

  def run_maintenance_horizon_sweep(
      self, owner_user_id: str, today_iso: str
  ) -> dict[str, Any]:
    """Idempotently spawns actionable To-Do tasks for any maintenance item within its lead-time window."""
    today_dt = _parse_iso_date(today_iso)
    trackers = self._repo.list_maintenance(owner_user_id)
    spawned_tasks: list[dict[str, Any]] = []
    upcoming_summary: list[dict[str, Any]] = []

    for tracker in trackers:
      due_dt = _parse_iso_date(tracker.next_due_date)
      days_until_due = (due_dt - today_dt).days
      is_overdue = days_until_due < 0
      within_lead_window = days_until_due <= tracker.lead_time_days

      existing_task = (
          self._repo.get_task(owner_user_id, tracker.active_spawned_task_id)
          if tracker.active_spawned_task_id
          else None
      )

      if within_lead_window and (
          existing_task is None or existing_task.status == "completed"
      ):
        priority = "p1_must_do" if is_overdue or days_until_due <= 2 else "p2_important"
        checklist_note = " • ".join(tracker.instructions_checklist)
        new_task = TaskItem(
            user_id=owner_user_id,
            title=f"[Maintenance] {tracker.title}",
            notes=f"Area: {tracker.area} | Est. Cost: ${tracker.estimated_cost_usd:.0f} | Steps: {checklist_note}",
            category="maintenance",
            priority=priority,
            due_date=tracker.next_due_date if not is_overdue else today_iso,
            estimated_minutes=30,
            energy_level="medium",
            sub_steps=list(tracker.instructions_checklist),
            status="todo",
        )
        self._repo.upsert_task(owner_user_id, new_task)
        updated_tracker = tracker.model_copy(
            update={"active_spawned_task_id": new_task.task_id}
        )
        self._repo.upsert_maintenance(owner_user_id, updated_tracker)
        spawned_tasks.append(new_task.model_dump())
        tracker = updated_tracker

      upcoming_summary.append({
          "tracker_id": tracker.tracker_id,
          "title": tracker.title,
          "area": tracker.area,
          "next_due_date": tracker.next_due_date,
          "days_until_due": days_until_due,
          "urgency_state": (
              "overdue"
              if is_overdue
              else ("due_soon" if within_lead_window else "on_track")
          ),
          "active_spawned_task_id": tracker.active_spawned_task_id,
          "interval_days": tracker.interval_days,
          "instructions_checklist": tracker.instructions_checklist,
      })

    return {
        "today_iso": today_iso,
        "newly_spawned_count": len(spawned_tasks),
        "newly_spawned_tasks": spawned_tasks,
        "maintenance_radar": upcoming_summary,
    }

  def complete_maintenance_cycle(
      self,
      owner_user_id: str,
      tracker_id: str,
      completed_date_iso: str,
  ) -> dict[str, Any]:
    """Marks a maintenance cycle complete and advances `next_due_date` by `interval_days`."""
    tracker = self._repo.get_maintenance(owner_user_id, tracker_id)
    if not tracker:
      raise HTTPException(
          status_code=404,
          detail=f"Maintenance tracker '{tracker_id}' not found.",
      )

    if tracker.active_spawned_task_id:
      linked_task = self._repo.get_task(
          owner_user_id, tracker.active_spawned_task_id
      )
      if linked_task and linked_task.status != "completed":
        self._repo.upsert_task(
            owner_user_id, linked_task.model_copy(update={"status": "completed"})
        )

    done_dt = _parse_iso_date(completed_date_iso)
    next_dt = done_dt + timedelta(days=tracker.interval_days)
    next_due_iso = next_dt.strftime("%Y-%m-%d")

    updated = tracker.model_copy(
        update={
            "last_completed_date": completed_date_iso,
            "next_due_date": next_due_iso,
            "active_spawned_task_id": None,
        }
    )
    self._repo.upsert_maintenance(owner_user_id, updated)
    return {
        "status": "cycle_reset",
        "tracker": updated.model_dump(),
        "next_due_date": next_due_iso,
        "coach_message": (
            f"Preventative maintenance win! '{tracker.title}' is complete. "
            f"Rolling next due date set for {next_due_iso} (+{tracker.interval_days} days)."
        ),
    }

  def get_slippage_alerts(
      self, owner_user_id: str, today_iso: str
  ) -> dict[str, Any]:
    """Detects overdue tasks and repeatedly snoozed tasks (`snooze_count >= 3`)."""
    active_tasks = self._repo.list_tasks(owner_user_id, status="todo")
    overdue = [t.model_dump() for t in active_tasks if t.due_date < today_iso]
    procrastinated = [
        t.model_dump() for t in active_tasks if t.snooze_count >= 3
    ]
    return {
        "today_iso": today_iso,
        "overdue_count": len(overdue),
        "overdue_tasks": overdue,
        "procrastinated_count": len(procrastinated),
        "procrastinated_tasks": procrastinated,
    }

  def break_down_procrastinated_task(
      self, owner_user_id: str, task_id: str
  ) -> TaskItem:
    """Decomposes an overwhelming or repeatedly snoozed task into three 10-minute micro-steps."""
    task = self._repo.get_task(owner_user_id, task_id)
    if not task:
      raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")

    micro_steps = [
        f"Step 1 (10m Starter): Set a 10-minute timer and clear/prepare just one small section for '{task.title[:45]}'",
        "Step 2 (10m Core Action): Sort or execute the single highest-impact piece without aiming for perfection",
        "Step 3 (5m Wrap-Up): Put away tools/items and check off your progress",
    ]
    updated = task.model_copy(
        update={
            "sub_steps": micro_steps,
            "estimated_minutes": min(task.estimated_minutes, 25),
            "energy_level": "low",
        }
    )
    return self._repo.upsert_task(owner_user_id, updated)
